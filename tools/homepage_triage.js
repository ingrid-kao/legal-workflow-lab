const routingModule={exports:{}};(function(module,exports){'use strict';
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

function triage(r, enteredUSD) {
  r = r && typeof r === 'object' ? r : {};
  const hasText = v => typeof v === 'string' && v.trim().length > 0;
  const red = RED_FIELDS.filter(k => YES(r[k]));
  const missing = [];
  if (!hasText(r.request_id) || !hasText(r.business_owner) || !['NDA','SaaS','Hardware supply','Equipment','Lease','Subcontract','Supply','Services','Other'].includes(r.type)) missing.push('valid request identity/type/owner');
  if (typeof r.value_usd !== 'number' || !Number.isFinite(r.value_usd) || r.value_usd < 0) missing.push('valid USD value');
  for (const k of RED_FIELDS) if (!YES(r[k]) && !NO(r[k])) missing.push(k);
  for (const k of ['entity_verified','signature_authority']) if (!YES(r[k])) missing.push(k);
  if (r.type === 'NDA') for (const k of ['template_unchanged','routine_purpose']) if (!YES(r[k]) && !NO(r[k])) missing.push(k);
  // Import issues stay visible even if a separate trigger requires RED.
  const conflicts = Object.keys(r.conflicting_inputs || {}).sort();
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
  return {policy_id:'OPS-DEMO-1.0',request_id:r.request_id || null,route,owners,reasons,
    ...(typeof enteredUSD === 'string' ? {value_threshold_usd:threshold} : {}),
    ...(conflicts.length ? {conflicting_fields:conflicts,conflict_notice:{
      en:'A field appears more than once or has multiple answers. Check the original form and confirm the correct response before closing the request or signing the agreement.',
      'zh-Hant':'同一欄位重複出現或有多筆答案。請核對原始表單，確認正確內容後再結案或簽約。'
    }} : {}),
    missing_inputs:missing,hold:route !== 'GREEN',approval_granted:false,
    instruction:route === 'GREEN' ? 'Eligible for approved self-service workflow only; delegation and signature controls still apply.' : 'Hold routing completion/execution until the named reviewers resolve the gate.'};
}
if (typeof module !== 'undefined') module.exports={triage,RED_FIELDS};
})(routingModule,routingModule.exports);
const {triage,RED_FIELDS}=routingModule.exports;const form=document.getElementById('triage-form');
/* The reason for the route, in a reader's words. The rule's own result keeps its codes. */
function explain(request,result){
 const out=[],value=request.value_usd,known=typeof value==='number'&&Number.isFinite(value)&&value>=0;
 if(result.route==='RED'){
  if(request.personal_data)out.push('Privacy/Security review required because personal data is involved.');
  if(request.controlled_technology)out.push('Trade compliance review required because controlled technology is involved.');
  if(request.shared_model_training)out.push('Product and Privacy/Security review required because shared-model training is allowed.');
  if(request.residuals)out.push('Legal and IP review required because a residuals right remains.');
  if(result.value_threshold_usd===250000)out.push('Senior Legal review required because the value is USD 250,000 or more.');
 } else if(result.route==='NEEDS INPUT'){
  if(!known)out.push('The request needs a valid contract value before it can be routed.');
  if(!request.entity_verified)out.push('Entity verification is missing, so the request goes back to the requester and Legal intake.');
 } else if(result.route==='YELLOW'){
  if(result.value_threshold_usd===100000)out.push('Legal and Finance review required because the value is USD 100,000 or more.');
  if(request.type!=='NDA')out.push('Legal review required because the agreement is not an NDA.');
  else if(!request.template_unchanged)out.push('Legal review required because the template has been changed.');
 } else out.push('A routine, unchanged NDA under USD 100,000 can use the delegated self-service route.');
 return out.length?out:result.reasons.map(reason=>reason.replaceAll('_',' '));
}
function renderRoute(){const raw=document.getElementById('value').value.trim();
 // A negative, nonzero fraction can underflow to -0 in binary floating point.
 const negative=raw.startsWith('-') && /[1-9]/.test(raw.split(/[eE]/,1)[0]);
 const request={request_id:'REQ-WEB-01',business_owner:'Maya Chen',type:document.getElementById('type').value,value_usd:raw===''||negative?null:Number(raw),entity_verified:!document.getElementById('identity').checked,signature_authority:true,template_unchanged:!document.getElementById('changed').checked,routine_purpose:true,legal_reference_policy_validated:true};for(const field of RED_FIELDS)request[field]=false;request.personal_data=document.getElementById('personal').checked;request.controlled_technology=document.getElementById('technology').checked;request.shared_model_training=document.getElementById('sharedmodel').checked;request.residuals=document.getElementById('residuals').checked;const result=triage(request,raw);const badge=document.getElementById('route');badge.textContent=result.route;badge.className='route '+(result.route==='RED'?'red':result.route==='YELLOW'?'yellow':result.route==='NEEDS INPUT'?'unknown':'');document.getElementById('owners').textContent=result.owners.join(' · ');document.getElementById('reasons').replaceChildren(...explain(request,result).map(reason=>{const li=document.createElement('li');li.textContent=reason;return li}));document.getElementById('missing').textContent=result.missing_inputs.length?'Missing: '+result.missing_inputs.join(', ').replaceAll('_',' '):'';document.getElementById('instruction').textContent=result.instruction;return result;}
/* Every change re-routes at once, so a changed fact never sits beside an old result. */
let typing;
form.addEventListener('submit',event=>{event.preventDefault();renderRoute()});
form.addEventListener('change',renderRoute);
form.addEventListener('input',event=>{if(event.target.type==='checkbox'||event.target.tagName==='SELECT')return;clearTimeout(typing);typing=setTimeout(renderRoute,200)});
/* v289 (Handoff 21 V007): a link opens only the sample request, so the result travels as a copied summary.
   It repeats every input and the route as shown on screen. Nothing is stored or sent. */
const shareMsg=document.getElementById('route-msg'),shareBox=document.getElementById('route-manual');
let shareRevision=0;
function clearShare(){shareRevision++;shareMsg.textContent='';shareBox.hidden=true;shareBox.value=''}
function routeSummary(zh){
 const text=el=>el?el.textContent.replace(/\s+/g,' ').trim():'',pair=(a,b)=>text(a).replace(/[？?]$/,'')+(zh?'：':': ')+b;
 // Keep the input literal, including trailing zeros, for direct re-entry.
 // Locale formatting can add grouping separators and round across a threshold.
 const type=document.getElementById('type'),raw=document.getElementById('value').value.trim();
 const value=raw===''?(zh?'未填':'blank'):raw;
 const heads=document.querySelectorAll('#routing .routing-result h3');
 const lines=[text(document.getElementById('routing-title'))+(zh?'（虛構案例）':' (fictional example)'),
  zh?'本例預設已確認簽署權限，用途屬於例行業務。':'Assumed in this example: signature authority is confirmed and the purpose is routine.',
  pair(document.querySelector('label[for="type"]'),text(type.options[type.selectedIndex])),
  pair(document.querySelector('label[for="value"]'),value)];
 for(const box of form.querySelectorAll('.checks input[type=checkbox]'))lines.push(pair(box.parentElement,box.checked?(zh?'是':'Yes'):(zh?'否':'No')));
 lines.push(pair(document.querySelector('#routing .routing-result-top .micro-label'),text(document.getElementById('route'))));
 lines.push(pair(heads[0],text(document.getElementById('owners'))));
 lines.push(text(heads[1]).replace(/[？?]$/,'')+(zh?'：':':'));
 document.querySelectorAll('#reasons li').forEach((li,i)=>lines.push((i+1)+'. '+text(li)));
 for(const id of ['missing','instruction'])if(text(document.getElementById(id)))lines.push(text(document.getElementById(id)));
 lines.push(text(document.querySelector('#routing .routing-result .gate')));
 return lines.join('\n');
}
document.getElementById('route-copy').addEventListener('click',async()=>{
 renderRoute();clearShare();
 // A delayed clipboard response must not restore a stale summary after an edit.
 const revision=shareRevision,zh=document.getElementById('main').lang==='zh-Hant',summary=routeSummary(zh);
 try{
  await navigator.clipboard.writeText(summary);
  if(revision===shareRevision)shareMsg.textContent=zh?'已複製送審摘要。':'Summary copied.';
 }catch(e){
  if(revision!==shareRevision)return;
  shareBox.value=summary;shareBox.hidden=false;shareBox.setAttribute('aria-label',zh?'送審摘要':'Routing summary');
  shareBox.focus();shareBox.select();
  shareMsg.textContent=zh?'瀏覽器擋住了複製。摘要已選取，請手動複製。':'Copying is blocked. The summary is selected, so copy it manually.';
 }
});
form.addEventListener('input',clearShare);form.addEventListener('change',clearShare);window.addEventListener('ik:worklanguage',clearShare);
renderRoute();
