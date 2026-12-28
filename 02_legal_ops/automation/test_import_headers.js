'use strict';
// Run in the automation directory with Node.js 18+. Uses fictional inputs only.
const assert = require('node:assert/strict');
const demo = require('./demo_request.json');
const {normalizeRequest, normalizeColumns, BOOL_KEYS} = require('./normalize_request');
const {triage, RED_FIELDS} = require('./triage');
const {readColumns} = require('./run_demo');

const fields = [
  ...BOOL_KEYS.map(k => [k, demo[k] ? 'Yes' : 'No', demo[k] ? 'No' : 'Yes']),
  ['value_usd', '8000', '250000'], ['type', 'NDA', 'Services'],
  ['request_id', 'REQ-DEMO-07', 'REQ-DEMO-08'], ['business_owner', 'Office A', 'Office B']
];
const patterns = [
  k=>k, k=>k, k=>k+' | Current', k=>k+'  | Current', k=>k+'\u00a0| Current',
  k=>k+'\u3000| Current', k=>' '+k+' | Current', k=>k+' ', k=>k+'|Current',
  k=>k+' |  Current', k=>k+'  | Current', k=>k+'  | Current', k=>k+' | Current',
  k=>k+' | Current', k=>k+'  | Current'
];
const trusted = {policyValidated:true};
function singleRoute(key) {
  if (RED_FIELDS.includes(key) || key === 'value_usd') return 'RED';
  if (['signature_authority','entity_verified'].includes(key)) return 'NEEDS INPUT';
  if (['template_unchanged','routine_purpose','type'].includes(key)) return 'YELLOW';
  return 'GREEN';
}
let count = 0;
for (const [key,a,b] of fields) {
  patterns.forEach((label,i)=>{
    const h = i + 1;
    const title = 'H' + String(h).padStart(2,'0') + ' ' + key;
    let raw = {...demo,business_owner:'Office A',[key]:a};
    if (h === 11 || h === 13) delete raw[key];
    if (h === 13) raw[key+' | Original'] = a;
    if (h === 12) raw = {[label(key)]:b,...raw};
    else raw[label(key)] = h === 2 ? [a,b] : b;
    if (h === 14) raw[key === 'controlled_technology' ? 'personal_data' : 'controlled_technology'] = true;
    const req = normalizeRequest(raw, {policyValidated:h !== 15});
    const result = triage(req);
    const single = h === 1 || h === 11;
    const expected = single ? singleRoute(key) : h === 14 ? 'RED' : 'NEEDS INPUT';
    assert.equal(result.route,expected,title);
    assert.equal(result.hold,expected !== 'GREEN',title);
    assert.equal(result.approval_granted,false,title);
    if (single) {
      assert.equal(req.conflicting_inputs,undefined,title);
    } else {
      assert.deepEqual(result.conflicting_fields,[key],title);
      assert(result.conflict_notice.en && result.conflict_notice['zh-Hant'],title);
      assert(result.missing_inputs.includes(key),title);
      assert.deepEqual(req.conflicting_inputs[key],h===12 ? [b,a] : [a,b],title);
      const original = Object.entries(raw);
      const entries = req.conflict_sources[key];
      assert.equal(entries.length,h===2 ? 1 : 2,title);
      for (const e of entries) assert.deepEqual(original[e.column-1],[e.label,e.value],title);
    }
    count++;
  });
}
assert.equal(count,240);
console.log('240 header checks passed.');

// H16. A known red flag must survive, but cannot resolve a separate conflict.
const problem = {...demo,personal_data:'No','personal_data  | Current':' Yes ',controlled_technology:true};
for (const entries of [Object.entries(problem),Object.entries(problem).reverse()]) {
  const req = normalizeColumns(entries,trusted);
  const r = triage(req);
  assert.equal(r.route,'RED');
  assert(r.reasons.includes('controlled_technology'));
  assert(r.owners.includes('Trade compliance specialist'));
  assert(r.missing_inputs.includes('personal_data'));
  assert.equal(r.hold,true);
  assert.equal(r.approval_granted,false);
  const cols = req.conflict_sources.personal_data;
  assert.deepEqual(cols.map(x=>[x.label,x.value]),entries.filter(([s])=>s.startsWith('personal_data')));
}
console.log('2 additional RED priority checks passed.');

// A different ID must never be guessed. Preserve its original spelling.
for (const k of ['personal data','Personal_Data','personal_data_v2','personal_\u200Bdata']) {
  const req = normalizeRequest({...demo,[k]:'Yes'},trusted);
  assert.equal(req.unmapped_inputs[0].label,k);
  assert.equal(triage(req).route,'NEEDS INPUT');
}
for (const k of ['personal_data\u200B | Form','personal_data｜項目','\tpersonal_data\t|\tUpdated']) {
  const req=normalizeRequest({...demo,[k]:'Yes'},trusted);
  assert.deepEqual(triage(req).conflicting_fields,['personal_data']);
}
const same = normalizeRequest({...demo,'personal_data | Current':[]},trusted);
assert.equal(triage(same).route,'NEEDS INPUT');
const other = normalizeRequest({...demo,type:'Services','routine_purpose | Other':'No'},trusted);
assert.equal(triage(other).route,'NEEDS INPUT');
const encoded = '{"business_owner":"A, B {\\"note\\"}", "personal_data":"No", "personal_dat\\u0061":"Yes"}';
const pairs=readColumns(encoded);
assert.deepEqual(pairs,[['business_owner','A, B {"note"}'],['personal_data','No'],['personal_data','Yes']]);
assert.deepEqual(normalizeColumns(pairs).conflicting_inputs.personal_data,['No','Yes']);
assert.equal(triage(normalizeRequest(demo)).route,'YELLOW');
assert.equal(triage(normalizeRequest(demo,trusted)).route,'GREEN');
const auditInput = [...pairs, ['legal_reference_policy_validated',true],['unfamiliar field','No']];
const traced = normalizeColumns(auditInput,{includeAudit:true});
assert.deepEqual(traced.audit.columns.map(e=>[e.label,e.value]),auditInput);
assert.deepEqual(traced.audit.columns.map(e=>e.status),['mapped','conflict','conflict','ignored_policy_input','unmapped']);
assert.equal(traced.audit.normalized.personal_data,null);
assert.equal(traced.audit.normalized.legal_reference_policy_validated,false);
assert.equal(normalizeColumns(auditInput).audit,undefined);
assert.equal(triage(traced).audit,undefined);
// Audit R13-03: the command line compares the amount as written, as the page does with the typed text.
{
  const {enteredUSD}=require('./normalize_request');
  const sample=JSON.parse(require('node:fs').readFileSync(require('node:path').join(__dirname,'demo_request.json'),'utf8'));
  const route=(amount,asText,patch={})=>{
    const text=JSON.stringify({...sample,...patch,value_usd:'@@'}).replace('"@@"',asText?JSON.stringify(amount):amount);
    const literals=[];const cols=readColumns(text,literals);
    const req=normalizeColumns(cols,{policyValidated:true});
    return triage(req,enteredUSD(cols,literals));
  };
  for(const asText of [true,false]){
    assert.equal(route('99999.99',asText).route,'GREEN');
    assert.equal(route('99999.999999999999',asText).route,'GREEN');
    assert.equal(route('99999.999999999999',asText).value_threshold_usd,null);
    assert.equal(route('100000',asText).route,'YELLOW');
    assert.equal(route('100000.00',asText).route,'YELLOW');
    assert.equal(route('100000.000000000001',asText).route,'YELLOW');
    assert.equal(route('249999.99999999999',asText).route,'YELLOW');
    assert.equal(route('249999.99999999999',asText).value_threshold_usd,100000);
    assert.equal(route('249999.99999999999',asText,{entity_verified:false}).route,'NEEDS INPUT');
    assert.equal(route('250000',asText).route,'RED');
    assert.equal(route('250000.0',asText).route,'RED');
    assert.equal(route('8000',asText).route,'GREEN');
  }
  // The reader's pairs keep their shape; a number's digits travel beside them.
  const literals=[];const cols=readColumns('{"request_id":"REQ-1","value_usd": 99999.999999999999 ,"note":"a: 12"}',literals);
  assert.deepEqual(cols,[['request_id','REQ-1'],['value_usd',100000],['note','a: 12']]);
  assert.deepEqual(literals,[,'99999.999999999999']);
  assert.equal(enteredUSD(cols,literals),'99999.999999999999');
  assert.equal(enteredUSD(cols),undefined);
  assert.equal(enteredUSD([['value_usd','1e5']]),undefined);
  assert.equal(enteredUSD([['value_usd','100'],['value_usd | Current','200']]),undefined);
  assert.equal(enteredUSD([['value_usd',[' 250000.00 ']]]),'250000.00');
  // A typed caller without the text keeps the numeric comparison.
  assert.equal(triage({...sample,legal_reference_policy_validated:true,value_usd:Number('99999.999999999999')}).route,'YELLOW');
}
console.log('Column mapping, policy, audit and repeated JSON label checks passed.');
