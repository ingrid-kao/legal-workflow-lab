'use strict';
// Conflicting form answers (node test_normalize_conflicts.js). The 87 routing tests stay in test_triage.js.
// A field with more than one answer must not be decided by the order of the answers: it is left unknown, listed in
// conflicting_inputs, and the request waits for a person. Known critical risk elsewhere still routes RED.
const assert=require('node:assert/strict');
const {triage}=require('./triage');
const {normalizeRequest}=require('./normalize_request');
const demo=require('./demo_request.json');
const base={...demo};delete base.legal_reference_policy_validated;
let count=0;
const run=(answers,config={policyValidated:true})=>{const request=normalizeRequest(answers,config);return {request,result:triage(request)};};
// the same conflict in both orders: never self-service, same route, the field named as missing and its answers kept
for(const [name,a,b,field,missing]of[
 ['two answers',{...base,personal_data:['No','Yes']},{...base,personal_data:['Yes','No']},'personal_data','personal_data'],
 ['two amounts',{...base,value_usd:['8000','250000']},{...base,value_usd:['250000','8000']},'value_usd','valid USD value'],
 ['same field twice',(()=>{const x={...base};delete x.personal_data;return {...x,'personal_data | A':'Yes','personal_data | B':'No'};})(),
  (()=>{const x={...base};delete x.personal_data;return {...x,'personal_data | B':'No','personal_data | A':'Yes'};})(),'personal_data','personal_data']]){
 const r1=run(a),r2=run(b);
 for(const r of[r1,r2]){
  assert.equal(r.result.route,'NEEDS INPUT',name);assert.equal(r.result.hold,true,name);assert.equal(r.result.approval_granted,false,name);
  assert(r.result.missing_inputs.includes(missing),name);assert.equal(r.request.conflicting_inputs[field].length,2,name);count++;
 }
 assert.deepEqual(r1.result,r2.result,name+': the order of the answers changes nothing');count++;
}
// two identical answers are still two answers for a single-answer field
{const r=run({...base,residuals:['No','No']});assert.equal(r.result.route,'NEEDS INPUT');assert.deepEqual(r.request.conflicting_inputs,{residuals:['No','No']});count++;}
// known critical risk elsewhere keeps the request RED and the conflicting field stays listed as missing
for(const answers of[['No','Yes'],['Yes','No']]){const r=run({...base,residuals:true,personal_data:answers});assert.equal(r.result.route,'RED');assert(r.result.missing_inputs.includes('personal_data'));count++;}
// one answer, given as a single value or a one-item list, is read as before and adds no conflict entry
{const a=run({...base,personal_data:['No']}),b=run({...base,personal_data:'No'});assert.deepEqual(a.request,b.request);assert.equal('conflicting_inputs' in a.request,false);assert.equal(a.result.route,'GREEN');count++;}
// an empty list is a missing answer, not a conflict
{const r=run({...base,personal_data:[]});assert.equal(r.request.personal_data,null);assert.equal('conflicting_inputs' in r.request,false);assert.equal(r.result.route,'NEEDS INPUT');count++;}
// without the policy setting nothing reaches GREEN either
{const r=run({...base,personal_data:['No','Yes']},{});assert.equal(r.request.legal_reference_policy_validated,false);assert.notEqual(r.result.route,'GREEN');count++;}
console.log(count+' conflict tests passed.');
