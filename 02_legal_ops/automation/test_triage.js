'use strict';
const assert=require('node:assert/strict');
const {triage,RED_FIELDS}=require('./triage');
const {normalizeRequest,BOOL_KEYS}=require('./normalize_request');
const base={request_id:'REQ-001',type:'NDA',business_owner:'Maya Chen',value_usd:99999,entity_verified:true,signature_authority:true,template_unchanged:true,routine_purpose:true,legal_reference_policy_validated:true};
for(const field of RED_FIELDS)base[field]=false;
let count=0;
function expectRoute(name,patch,expected){const result=triage({...base,...patch});assert.equal(result.route,expected,name);assert.equal(result.approval_granted,false,name);count++;}
for(const [value,route]of[[0,'GREEN'],[99999,'GREEN'],[100000,'YELLOW'],[249999,'YELLOW'],[250000,'RED'],[250001,'RED'],[null,'NEEDS INPUT'],[-1,'NEEDS INPUT'],['250000','NEEDS INPUT'],[Infinity,'NEEDS INPUT'],[NaN,'NEEDS INPUT']])expectRoute('amount '+String(value),{value_usd:value},route);
for(const field of RED_FIELDS){expectRoute(field+' true',{[field]:true},'RED');expectRoute(field+' unknown',{[field]:null},'NEEDS INPUT');expectRoute(field+' critical with missing amount',{[field]:true,value_usd:null},'RED');}
for(const type of['Supply','SaaS','Services','Hardware supply','Equipment','Lease','Subcontract','Other'])expectRoute('non-NDA '+type,{type},'YELLOW');
for(const field of['request_id','business_owner','type'])expectRoute('blank '+field,{[field]:' '},'NEEDS INPUT');
for(const field of['entity_verified','signature_authority','template_unchanged','routine_purpose'])expectRoute('missing '+field,{[field]:null},'NEEDS INPUT');
expectRoute('changed NDA',{template_unchanged:false},'YELLOW');expectRoute('non-routine purpose',{routine_purpose:false},'YELLOW');expectRoute('policy not validated',{legal_reference_policy_validated:false},'YELLOW');expectRoute('high value and missing verification',{value_usd:250000,entity_verified:null},'RED');
assert(triage({...base,personal_data:true}).owners.includes('Privacy/Security'));count++;
assert(triage({...base,controlled_technology:true}).owners.includes('Trade compliance specialist'));count++;
// the handbook (Clause clinic, purpose and AI use): shared-model training goes to Legal, Product and Privacy/Security
for(const patch of[{template_unchanged:false,value_usd:8000},{type:'SaaS',value_usd:8000}]){const r=triage({...base,...patch,shared_model_training:true});assert.equal(r.route,'RED');assert.equal(r.hold,true);for(const o of['Senior Legal','Product','Privacy/Security'])assert(r.owners.includes(o),o);count++;}
{const r=triage({...base,shared_model_training:true,personal_data:true});assert.equal(r.owners.filter(o=>o==='Privacy/Security').length,1);count++;}
assert(!triage({...base,residuals:true}).owners.includes('Product'));count++;
// the NDA playbook: any residuals right is RED for Legal and IP. It stays with shared-model training and a missing value.
{const r=triage({...base,residuals:true});assert.equal(r.route,'RED');for(const o of['Senior Legal','Finance','Business owner','IP'])assert(r.owners.includes(o),o);count++;}
{const r=triage({...base,template_unchanged:false,residuals:true,shared_model_training:true});for(const o of['IP','Product','Privacy/Security'])assert(r.owners.includes(o),o);count++;}
{const r=triage({...base,residuals:true,value_usd:null});assert.equal(r.route,'RED');assert(r.owners.includes('IP'));assert(r.missing_inputs.includes('valid USD value'));count++;}
for(const amount of['$1,000','1,000','1 000','','-1','NaN','Infinity']){assert.equal(normalizeRequest({value_usd:amount}).value_usd,null,amount);count++;}
for(const [amount,expected]of[['0',0],['100000',100000],['250000.25',250000.25],['.5',0.5]]){assert.equal(normalizeRequest({value_usd:amount}).value_usd,expected);count++;}
for(const field of BOOL_KEYS){assert.equal(normalizeRequest({[field]:' Yes '})[field],true);assert.equal(normalizeRequest({[field]:'No'})[field],false);assert.equal(normalizeRequest({[field]:'Unknown'})[field],null);count++;}
assert.equal(normalizeRequest(null).value_usd,null);count++;
assert.equal(normalizeRequest({value_usd:'0',legal_reference_policy_validated:true}).legal_reference_policy_validated,false);count++;
assert.equal(normalizeRequest({value_usd:'0'},{policyValidated:true}).legal_reference_policy_validated,true);count++;
const labels=normalizeRequest({'request_id | Reference':[' REQ-002 '],'business_owner':[' Maya Chen '],value_usd:['0']});assert.equal(labels.request_id,'REQ-002');assert.equal(labels.business_owner,'Maya Chen');assert.equal(labels.value_usd,0);count++;
// Audit R13-01: a request ID or owner that only looks filled. Counted apart from the 90 routing tests above.
const routing=count;
const BLANKS=['',' ','\u200b','\u200c','\u200d','\u2060','\ufeff','\u3000','\u00a0',' \u200b ','\u00ad','\u202f','\u200e','\u200f','\u2063','\u200b\u2060'];
for(const blank of BLANKS)for(const field of ['request_id','business_owner']){
  const r=triage({...base,[field]:blank});
  assert.equal(r.route,'NEEDS INPUT',field);assert.equal(r.hold,true);assert.equal(r.approval_granted,false);
  assert(r.missing_inputs.includes('valid request identity/type/owner'));
  assert.deepEqual(r.unreadable_fields.map(x=>x.field),[field]);
  assert.equal(r.unreadable_fields[0].entered,[...blank].map(ch=>'U+'+ch.codePointAt(0).toString(16).toUpperCase().padStart(4,'0')).join(' '));
  assert.match(r.identity_notice.en,field==='request_id'?/^Enter a readable request ID\. Check it/:/^Enter the name of the business owner in readable form\. Check it/);count++;
}
{const r=triage({...base,request_id:'\u200b',business_owner:'\u200b'});assert.equal(r.route,'NEEDS INPUT');assert.deepEqual(r.unreadable_fields,[{field:'request_id',entered:'U+200B'},{field:'business_owner',entered:'U+200B'}]);
 assert.equal(r.identity_notice.en,'Enter a readable request ID and the name of the business owner. Check both against the original request.');assert.equal(r.identity_notice['zh-Hant'],'請填寫可辨識的案號及業務負責人姓名，並核對原始收件紀錄。');count++;}
{const r=triage({...base,request_id:'\u200b',business_owner:'\u200b',legal_reference_policy_validated:false});assert.equal(r.route,'NEEDS INPUT');count++;}
{const r=triage({...base,request_id:'\u200b',controlled_technology:true});assert.equal(r.route,'RED');assert.equal(r.hold,true);assert(r.owners.includes('Trade compliance specialist'));assert(r.missing_inputs.includes('valid request identity/type/owner'));assert.deepEqual(r.unreadable_fields,[{field:'request_id',entered:'U+200B'}]);count++;}
{const r=triage({...base,business_owner:'\u200b',personal_data:true});assert.equal(r.route,'RED');assert(r.owners.includes('Privacy/Security'));assert.equal(r.unreadable_fields[0].field,'business_owner');count++;}
{const r=triage({...base,business_owner:'\u2060',entity_verified:false});assert.equal(r.route,'NEEDS INPUT');assert(r.missing_inputs.includes('entity_verified'));assert(r.missing_inputs.includes('valid request identity/type/owner'));count++;}
{const r=triage({...base,request_id:'\u200b',signature_authority:false});assert.equal(r.route,'NEEDS INPUT');assert(r.missing_inputs.includes('signature_authority'));assert.equal(r.unreadable_fields[0].field,'request_id');count++;}
{const r=triage({...base,request_id:'\u200b',type:'Equipment'});assert.equal(r.route,'NEEDS INPUT');count++;}
// Readable entries stay as they are: a joiner inside a name, Chinese, a space inside, a hidden character inside an ID.
for(const [field,value] of [['business_owner','\u675c\u200d\u5a01'],['business_owner','\u65e5\u6708\u516c\u53f8'],['request_id','\u65e5\u6708\u516c\u53f8'],['business_owner','Office A'],['request_id','REQ-\u200bDEMO-07'],['request_id','7']]){
  const r=triage({...base,[field]:value});assert.equal(r.route,'GREEN',value);assert.equal(r.unreadable_fields,undefined);assert.equal(r.identity_notice,undefined);if(field==='request_id')assert.equal(r.request_id,value);count++;
}
for(const value of ['-','?','\u3164','\u2800'])assert.equal(triage({...base,business_owner:value}).route,'NEEDS INPUT',value),count++;
assert.equal(triage(base).unreadable_fields,undefined);count++;
// The result gives no request ID when none can be read. What was typed stays in unreadable_fields.
for(const [value,entered] of [['\u200b','U+200B'],[' ','U+0020'],['?','U+003F']]){
  const r=triage({...base,request_id:value});assert.equal(r.request_id,null);assert.deepEqual(r.unreadable_fields,[{field:'request_id',entered}]);count++;
}
// Two answers for the ID or the owner are a conflict to settle, not an unreadable entry.
for(const [field,answers] of [['request_id',['REQ-001','REQ-002']],['request_id',['REQ-001','REQ-001']],['request_id',['REQ-001','\u200b']],['business_owner',['Maya Chen','Lena Ortiz']]]){
  const r=triage(normalizeRequest({...base,[field]:answers},{policyValidated:true}));
  assert.equal(r.route,'NEEDS INPUT',field);assert.equal(r.hold,true);assert.deepEqual(r.conflicting_fields,[field]);assert(r.missing_inputs.includes(field));
  assert.match(r.conflict_notice.en,/^A field appears more than once/);assert.equal(r.unreadable_fields,undefined);assert.equal(r.identity_notice,undefined);count++;
}
// The other field is still named when it cannot be read.
{const r=triage(normalizeRequest({...base,request_id:['REQ-001','REQ-002'],business_owner:'\u200b'},{policyValidated:true}));assert.deepEqual(r.conflicting_fields,['request_id']);
 assert.deepEqual(r.unreadable_fields,[{field:'business_owner',entered:'U+200B'}]);assert.match(r.identity_notice.en,/^Enter the name of the business owner in readable form/);count++;}
console.log(`${routing} tests passed.`);
console.log(`${count-routing} unreadable-field checks passed.`);
