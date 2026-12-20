"use strict";
const BOOL_KEYS=['entity_verified','signature_authority','template_unchanged','routine_purpose','personal_data','controlled_technology','shared_model_training','unlimited_liability','commercial_exclusivity','residuals','sanctions_export_alert','other_red_flag'];
// A form export can give one field several answers, or carry the same field twice under labels that share a prefix.
// Each field needs exactly one answer. A field with more than one is left unknown and listed in conflicting_inputs
// with the answers as received, so the request waits for a person instead of being decided by whichever answer
// happens to come first. An unknown red-flag field keeps the request out of self-service (see triage.js).
function normalizeRequest(answers,config={}) {
 const seen={};
 if(answers && typeof answers==='object' && !Array.isArray(answers))for(const [key,entry]of Object.entries(answers)){
  const k=key.split(' | ')[0];
  (seen[k]=seen[k]||[]).push(...(Array.isArray(entry)?entry:[entry]));
 }
 const raw={},conflicts={};
 for(const [k,list]of Object.entries(seen)){
  if(list.length===1)raw[k]=list[0];
  else if(list.length>1)conflicts[k]=list.map(v=>String(v).trim());
 }
 const bool=v=>v===true||String(v).trim().toLowerCase()==='yes'?true:v===false||String(v).trim().toLowerCase()==='no'?false:null;
 const amount=String(raw.value_usd??'').trim();
 const parsed=/^(?:\d+(?:\.\d+)?|\.\d+)$/.test(amount)?Number(amount):null;
 const result={request_id:String(raw.request_id??'').trim(),business_owner:String(raw.business_owner??'').trim(),type:raw.type??null,value_usd:Number.isFinite(parsed)?parsed:null};
 for(const key of BOOL_KEYS)result[key]=bool(raw[key]);
 result.legal_reference_policy_validated=config.policyValidated===true;
 if(Object.keys(conflicts).length)result.conflicting_inputs=conflicts;
 return result;
}
module.exports={normalizeRequest,BOOL_KEYS};
