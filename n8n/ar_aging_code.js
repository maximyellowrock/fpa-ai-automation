// ==========================================================
// AR aging + payment reminders + credit limit check
// Input: settings, customers, sales invoices, reminder log
// Output: one item per result, with a "type" field:
//   type = "aging"        -> one row per customer for the ar_aging sheet
//   type = "reminder"     -> one email per customer with overdue invoices
//   type = "credit_alert" -> one Telegram message if a customer is over the limit
// ==========================================================

// ---- 1. Read the data from the earlier nodes ----
// settings: trim column names and values, so "test_mode " or " TRUE" still work
const rawSettings = $('Read settings').first().json;
const settings = {};
for (const [k, v] of Object.entries(rawSettings)) {
  settings[String(k).trim().toLowerCase()] = typeof v === 'string' ? v.trim() : v;
}
const customers = $('Read customers').all().map(i => i.json);
const invoices = $('Read invoices').all().map(i => i.json);
const log = $('Read reminder log').all().map(i => i.json).filter(r => r.customer_id);

// ---- 2. Settings and small helpers ----
const DAY = 24 * 60 * 60 * 1000;
// as_of_date fixes "today" so the result can be checked against the answer key.
// Remove it from the settings sheet to use the real date.
const asOf = settings.as_of_date ? new Date(String(settings.as_of_date).slice(0, 10) + 'T00:00:00Z') : new Date();
// Safety first: test mode stays ON unless the sheet says exactly FALSE.
// If the setting is missing or misspelled, emails still go to the test address only.
const testMode = String(settings.test_mode ?? 'true').toLowerCase() !== 'false';
const testEmail = settings.test_email;
if (testMode && !testEmail) {
  throw new Error('test_mode is on but test_email is empty in the settings sheet. No emails were sent.');
}
const cooldownDays = Number(settings.reminder_cooldown_days || 7);
const now = new Date().toISOString().slice(0, 16).replace('T', ' ');

const num = v => Number(String(v ?? '').replace(/[£,\s]/g, '')) || 0;
const round2 = v => Math.round(v * 100) / 100;
const toDate = s => new Date(String(s).slice(0, 10) + 'T00:00:00Z');
const gbp = v => '£' + v.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ukDate = d => `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;

function bucket(daysOverdue) {
  if (daysOverdue <= 0) return 'not_due';
  if (daysOverdue <= 30) return 'd1_30';
  if (daysOverdue <= 60) return 'd31_60';
  if (daysOverdue <= 90) return 'd61_90';
  return 'd90_plus';
}

// ---- 3. Open invoices with days overdue ----
const open = invoices
  .map(inv => {
    const due = toDate(inv.due_date);
    return {
      invoice_id: inv.invoice_id,
      customer_id: inv.customer_id,
      due,
      outstanding: num(inv.outstanding_gbp),
      days_overdue: Math.round((asOf - due) / DAY),
    };
  })
  .filter(o => o.outstanding > 0.005);

// ---- 4. Aging table: one row per customer ----
const aging = {};
for (const c of customers) {
  aging[c.customer_id] = {
    customer_id: c.customer_id, customer_name: c.customer_name,
    not_due: 0, d1_30: 0, d31_60: 0, d61_90: 0, d90_plus: 0, total_gbp: 0,
    credit_limit_gbp: num(c.credit_limit_gbp), over_credit_limit: false, updated_at: now,
  };
}
for (const o of open) {
  const row = aging[o.customer_id];
  row[bucket(o.days_overdue)] += o.outstanding;
  row.total_gbp += o.outstanding;
}
const agingRows = Object.values(aging).map(r => {
  for (const k of ['not_due', 'd1_30', 'd31_60', 'd61_90', 'd90_plus', 'total_gbp']) r[k] = round2(r[k]);
  r.over_credit_limit = r.total_gbp > r.credit_limit_gbp;
  return r;
});

// ---- 5. Reminder emails: one per customer with overdue invoices ----
// Read sent_at in both formats: "2026-12-06 22:11" and UK "06/12/2026 22:11:00".
// If a date cannot be read, treat it as "sent today" (safer: no duplicate email).
function parseSent(v) {
  const s = String(v ?? '').trim();
  let m = s.match(/^(\d{4})-(\d{2})-(\d{2})[ T]?(\d{2})?:?(\d{2})?/);
  if (m) return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0)));
  m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})\s*(\d{1,2})?:?(\d{2})?/);
  if (m) return new Date(Date.UTC(+m[3], +m[2] - 1, +m[1], +(m[4] || 0), +(m[5] || 0)));
  return new Date();
}
const lastSent = {};
for (const r of log) {
  const t = parseSent(r.sent_at);
  if (!lastSent[r.customer_id] || t > lastSent[r.customer_id]) lastSent[r.customer_id] = t;
}

const TEXT = {
  friendly: {
    subject: 'Payment reminder: overdue invoices',
    intro: 'We hope you are well. Our records show that the invoices below are now past their due date.',
    ask: 'If you have already paid, please ignore this email. Otherwise, please arrange payment as soon as possible.',
  },
  firm: {
    subject: 'Second reminder: overdue balance of {total}',
    intro: 'The invoices below are still unpaid, and some are now more than 30 days overdue.',
    ask: 'Please arrange payment within 7 days, or reply to this email if there is a problem with any invoice.',
  },
  final: {
    subject: 'Final notice: overdue balance of {total}',
    intro: 'This is a final notice. Some of the invoices below are now more than 60 days overdue.',
    ask: 'Please pay within 7 days. If we do not receive payment or hear from you, we may put your account on hold.',
  },
};

const reminders = [];
for (const c of customers) {
  const overdue = open.filter(o => o.customer_id === c.customer_id && o.days_overdue > 0)
    .sort((a, b) => b.days_overdue - a.days_overdue);
  if (overdue.length === 0) continue;

  // cooldown: no second email to the same customer within N days
  const last = lastSent[c.customer_id];
  if (last && (asOf - last) / DAY < cooldownDays) continue;

  const maxDays = overdue[0].days_overdue;
  const level = maxDays <= 30 ? 'friendly' : maxDays <= 60 ? 'firm' : 'final';
  const total = round2(overdue.reduce((s, o) => s + o.outstanding, 0));
  const t = TEXT[level];
  const lines = overdue.map(o =>
    `- ${o.invoice_id}, due ${ukDate(o.due)}, ${gbp(o.outstanding)} (${o.days_overdue} days overdue)`).join('\n');

  const body = [
    `Dear ${c.contact_name},`, '',
    t.intro, '',
    lines, '',
    `Total overdue: ${gbp(total)}`, '',
    t.ask, '',
    'Kind regards,', 'Credit Control', 'Thameside Catering Supplies Ltd',
  ].join('\n');

  const subject = t.subject.replace('{total}', gbp(total));
  reminders.push({
    type: 'reminder',
    to: testMode ? testEmail : c.email,
    subject: testMode ? `[TEST - for ${c.email}] ${subject}` : subject,
    body,
    // fields for the reminder_log sheet
    sent_at: now,
    invoice_id: overdue.map(o => o.invoice_id).join(';'),
    customer_id: c.customer_id,
    customer_name: c.customer_name,
    sent_to: testMode ? testEmail : c.email,
    days_overdue: maxDays,
    outstanding_gbp: total,
    reminder_level: level,
  });
}

// ---- 6. Credit limit alert (one message for all customers) ----
const breaches = agingRows.filter(r => r.over_credit_limit);
const alerts = breaches.length === 0 ? [] : [{
  type: 'credit_alert',
  text: '⚠️ Credit limit alert (' + ukDate(asOf) + ')\n\n' + breaches.map(r =>
    `${r.customer_name}: balance ${gbp(r.total_gbp)}, limit ${gbp(r.credit_limit_gbp)}, over by ${gbp(round2(r.total_gbp - r.credit_limit_gbp))}`
  ).join('\n') + '\n\nAction: review new orders before delivery.',
}];

// ---- 7. Output ----
return [
  ...agingRows.map(r => ({ json: { type: 'aging', ...r } })),
  ...reminders.map(r => ({ json: r })),
  ...alerts.map(a => ({ json: a })),
];
