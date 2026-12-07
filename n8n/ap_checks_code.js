// ==========================================================
// AP invoice checks
// The AI only READS the invoice. This code DECIDES:
//   1. Does net + VAT = total?
//   2. Is the supplier in our master data?
//   3. Is this invoice already in the AP ledger (duplicate)?
//   4. Is the due date missing? -> calculate it from payment terms
//   5. Is the total over the approval limit?
// Output: one item per invoice, ready for the ap_review sheet,
// plus alert_text for Telegram when someone must act.
// ==========================================================

// ---- 1. Data from earlier nodes ----
const rawSettings = $('Read settings').first().json;
const settings = {};
for (const [k, v] of Object.entries(rawSettings)) {
  settings[String(k).trim().toLowerCase()] = typeof v === 'string' ? v.trim() : v;
}
const approvalLimit = Number(settings.ap_approval_limit_gbp || 5000);
const suppliers = $('Read suppliers').all().map(i => i.json);
const ledger = $('Read AP ledger').all().map(i => i.json);
const files = $('List inbox files').all().map(i => i.json);

// ---- 2. Helpers ----
const num = v => (v === null || v === undefined || v === '') ? null
  : Number(String(v).replace(/[£,\s]/g, ''));
const round2 = v => Math.round(v * 100) / 100;
const clean = s => String(s ?? '').toLowerCase().replace(/[^a-z0-9]/g, '');
const gbp = v => '£' + Number(v).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const addDays = (iso, days) => {
  const d = new Date(iso + 'T00:00:00Z');
  d.setUTCDate(d.getUTCDate() + Number(days));
  return d.toISOString().slice(0, 10);
};
const now = new Date().toISOString().slice(0, 16).replace('T', ' ');

function readAiJson(item) {
  // Gemini can return the text in different places; join all text parts
  const parts = item.content?.parts ?? item.parts ?? [];
  let text = parts.map(p => p.text || '').join('');
  if (!text && typeof item.text === 'string') text = item.text;
  text = text.replace(/```json|```/g, '').trim();
  try { return JSON.parse(text); } catch (e) { return null; }
}

// ---- 3. Check every invoice ----
return $input.all().map((item, i) => {
  const file = files[item.pairedItem?.item ?? i] || {};
  const ai = readAiJson(item.json);
  const issues = [];   // problems that BLOCK payment
  const notes = [];    // information only

  if (!ai) {
    return { json: {
      processed_at: now, file_name: file.name, supplier_name: '', supplier_id: '',
      supplier_invoice_ref: '', invoice_date: '', due_date: '', net_gbp: '', vat_gbp: '', gross_gbp: '',
      status: 'needs_review', issues: 'AI could not read this file', approval: 'not_required',
      needs_alert: true,
      alert_text: `⚠️ AP invoice needs review\nFile: ${file.name}\nProblem: the AI could not read this file.`,
    } };
  }

  const net = num(ai.net_gbp), vat = num(ai.vat_gbp), gross = num(ai.gross_gbp);

  // Check 1: net + VAT = total
  if (net === null || vat === null || gross === null) {
    issues.push('amounts missing on invoice');
  } else if (Math.abs(net + vat - gross) > 0.01) {
    issues.push(`total does not add up: net ${gbp(net)} + VAT ${gbp(vat)} = ${gbp(round2(net + vat))}, but invoice total is ${gbp(gross)}`);
  }

  // Check 2: supplier in master data
  const supplier = suppliers.find(s => clean(s.supplier_name) === clean(ai.supplier_name))
    || suppliers.find(s => clean(ai.supplier_name).includes(clean(s.supplier_name)) || clean(s.supplier_name).includes(clean(ai.supplier_name)));
  if (!supplier) {
    issues.push('new supplier, not in master data: check bank details before paying');
  }

  // Check 3: duplicate (same invoice reference already in the AP ledger)
  const dup = ledger.find(b => clean(b.supplier_invoice_ref) === clean(ai.supplier_invoice_ref)
    && (!supplier || b.supplier_id === supplier.supplier_id));
  if (dup) {
    issues.push(`possible duplicate: already in AP ledger as ${dup.bill_id} (${dup.status})`);
  }

  // Check 4: due date missing -> use payment terms
  let dueDate = ai.due_date && ai.due_date !== 'null' ? ai.due_date : null;
  if (!dueDate && ai.invoice_date) {
    const terms = ai.payment_terms_days ?? (supplier ? supplier.payment_terms_days : null);
    if (terms !== null && terms !== undefined && terms !== '') {
      dueDate = addDays(ai.invoice_date, terms);
      notes.push(`due date not on invoice: calculated from ${terms}-day terms`);
    } else {
      issues.push('due date missing and no payment terms found');
    }
  }

  // Check 5: approval limit
  const needsApproval = gross !== null && gross > approvalLimit;

  const status = issues.length > 0 ? 'needs_review'
    : needsApproval ? 'awaiting_approval'
    : 'ready_to_pay';

  const lines = [
    `File: ${file.name}`,
    `Supplier: ${ai.supplier_name} (${ai.supplier_invoice_ref})`,
    `Total: ${gross !== null ? gbp(gross) : 'n/a'}, due ${dueDate || 'n/a'}`,
  ];
  let alertText = '';
  if (status === 'needs_review') {
    alertText = ['⚠️ AP invoice needs review', ...lines, '', 'Problems:', ...issues.map(x => '- ' + x)].join('\n');
  } else if (status === 'awaiting_approval') {
    alertText = ['📝 AP invoice needs approval', ...lines, '', `Reason: total is over the ${gbp(approvalLimit)} approval limit.`].join('\n');
  }

  return { json: {
    processed_at: now,
    file_name: file.name,
    supplier_name: ai.supplier_name,
    supplier_id: supplier ? supplier.supplier_id : '',
    supplier_invoice_ref: ai.supplier_invoice_ref,
    invoice_date: ai.invoice_date,
    due_date: dueDate || '',
    net_gbp: net, vat_gbp: vat, gross_gbp: gross,
    status,
    issues: [...issues, ...notes].join(' | '),
    approval: needsApproval ? 'required' : 'not_required',
    needs_alert: status !== 'ready_to_pay',
    alert_text: alertText,
  } };
});
