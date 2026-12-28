'use strict';
const RED_FIELDS = ['personal_data','controlled_technology','shared_model_training',
  'unlimited_liability','commercial_exclusivity','residuals','sanctions_export_alert','other_red_flag'];
const YES = v => v === true || String(v).toLowerCase() === 'yes';
const NO = v => v === false || String(v).toLowerCase() === 'no';
// The form accepts fractional dollars. For whole-dollar thresholds, compare
// the decimal digits when a Number could have rounded up to the boundary.
// Typed callers without form text continue to use their numeric value.
function reachesUSD(amount, threshold, entered) {
  if (!Number.isFinite(amount)) return false;
  if (amount !== threshold || typeof entered !== 'string') return amount >= threshold;
  const parts = /^(\d*)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/.exec(entered);
  if (!parts || Number(entered) !== amount) return amount >= threshold;
  const digits = parts[1] + (parts[2] || '');
  const first = digits.search(/[1-9]/);
  const wholeLength = parts[1].length + Number(parts[3] || 0) - first;
  const limit = String(threshold);
  if (wholeLength !== limit.length) return wholeLength > limit.length;
  const whole = digits.slice(first, first + wholeLength).padEnd(wholeLength, '0');
  return whole >= limit;
}

// What to ask for when the request ID or the business owner cannot be read.
const IDENTITY_NOTICE = {
  'request_id':{en:'Enter a readable request ID. Check it against the original request.','zh-Hant':'請填寫可辨識的案號，並核對原始收件紀錄。'},
  'business_owner':{en:'Enter the name of the business owner in readable form. Check it against the original request.','zh-Hant':'請填寫可辨識的業務負責人姓名，並核對原始收件紀錄。'},
  'request_id+business_owner':{en:'Enter a readable request ID and the name of the business owner. Check both against the original request.','zh-Hant':'請填寫可辨識的案號及業務負責人姓名，並核對原始收件紀錄。'}
};
// An unreadable entry as code points, so that a reviewer can see what was typed.
const codePoints = v => typeof v === 'string' ? [...v].map(ch => 'U+' + ch.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')).join(' ') : '';

function triage(r, enteredUSD) {
  r = r && typeof r === 'object' ? r : {};
  // A field is filled when a reader can see a letter or a digit in it. Spaces, zero-width and other
  // format characters and fillers that draw nothing do not count. The request keeps the entry as typed.
  // The result gives no request ID when none can be read, and lists the code points instead.
  const hasText = v => typeof v === 'string' && /[\p{L}\p{N}]/u.test(v.replace(/[\u115F\u1160\u3164\uFFA0]/gu, ''));
  const noText = ['request_id','business_owner'].filter(k => !hasText(r[k]));
  // Two answers for one field are a conflict to settle, not an unreadable entry.
  const conflicts = Object.keys(r.conflicting_inputs || {}).sort();
  const unreadable = noText.filter(k => !conflicts.includes(k));
  const red = RED_FIELDS.filter(k => YES(r[k]));
  const missing = [];
  if (noText.length || !['NDA','SaaS','Hardware supply','Equipment','Lease','Subcontract','Supply','Services','Other'].includes(r.type)) missing.push('valid request identity/type/owner');
  if (typeof r.value_usd !== 'number' || !Number.isFinite(r.value_usd) || r.value_usd < 0) missing.push('valid USD value');
  for (const k of RED_FIELDS) if (!YES(r[k]) && !NO(r[k])) missing.push(k);
  for (const k of ['entity_verified','signature_authority']) if (!YES(r[k])) missing.push(k);
  if (r.type === 'NDA') for (const k of ['template_unchanged','routine_purpose']) if (!YES(r[k]) && !NO(r[k])) missing.push(k);
  // Import issues stay visible even if a separate trigger requires RED.
  for (const field of conflicts) if (!missing.includes(field)) missing.push(field);
  if (r.unmapped_inputs?.length) missing.push('unmapped form columns');
  const threshold = reachesUSD(r.value_usd, 250000, enteredUSD) ? 250000
    : reachesUSD(r.value_usd, 100000, enteredUSD) ? 100000 : null;
  if (threshold === 250000) red.push('value >= USD 250,000');
  let route, owners, reasons;
  // Known critical risk always stays visible, even when another input is missing.
  if (red.length) { route='RED'; owners=['Senior Legal','Finance','Business owner']; if (YES(r.personal_data)) owners.push('Privacy/Security'); if (YES(r.shared_model_training)) { owners.push('Product'); if (!owners.includes('Privacy/Security')) owners.push('Privacy/Security'); } if (YES(r.controlled_technology) || YES(r.sanctions_export_alert)) owners.push('Trade compliance specialist'); if (YES(r.residuals)) owners.push('IP'); reasons=red; }
  else if (missing.length) { route='NEEDS INPUT'; owners=['Requester','Legal intake']; reasons=missing; }
  else if (threshold === 100000 || r.type !== 'NDA' || !YES(r.template_unchanged) || !YES(r.routine_purpose) || !YES(r.legal_reference_policy_validated)) {
    route='YELLOW'; owners=['Legal','Finance']; reasons=['Legal review required: value, document type or approved-paper gate'];
  } else { route='GREEN'; owners=['Authorized business delegate']; reasons=['Routine unchanged approved mutual NDA; eligibility gates satisfied']; }
  return {policy_id:'OPS-DEMO-1.0',request_id:hasText(r.request_id) ? r.request_id : null,route,owners,reasons,
    ...(typeof enteredUSD === 'string' ? {value_threshold_usd:threshold} : {}),
    ...(conflicts.length ? {conflicting_fields:conflicts,conflict_notice:{
      en:'A field appears more than once or has multiple answers. Check the original form and confirm the correct response before closing the request or signing the agreement.',
      'zh-Hant':'同一欄位重複出現或有多筆答案。請核對原始表單，確認正確內容後再結案或簽約。'
    }} : {}),
    ...(unreadable.length ? {unreadable_fields:unreadable.map(field => ({field,entered:codePoints(r[field])})),identity_notice:IDENTITY_NOTICE[unreadable.join('+')]} : {}),
    missing_inputs:missing,hold:route !== 'GREEN',approval_granted:false,
    instruction:route === 'GREEN' ? 'Eligible for approved self-service workflow only; delegation and signature controls still apply.' : 'Hold routing completion/execution until the named reviewers resolve the gate.'};
}
if (typeof module !== 'undefined') module.exports={triage,RED_FIELDS};
