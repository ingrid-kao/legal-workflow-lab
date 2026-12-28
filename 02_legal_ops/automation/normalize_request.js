'use strict';
const BOOL_KEYS=['entity_verified','signature_authority','template_unchanged','routine_purpose','personal_data','controlled_technology','shared_model_training','unlimited_liability','commercial_exclusivity','residuals','sanctions_export_alert','other_red_flag'];
const FIELDS = new Set(['request_id', 'business_owner', 'type', 'value_usd', ...BOOL_KEYS]);

// Match only field IDs in the form schema. A caption starts at the first pipe.
// Whitespace inside an ID remains significant. An unfamiliar ID needs a person.
function fieldName(label) {
  return label.split(/[|\uFF5C]/u, 1)[0].replace(/^[\s\u200B]+|[\s\u200B]+$/gu, '');
}
function yesNo(v) {
  if (typeof v === 'boolean') return v;
  const text = typeof v === 'string' ? v.trim().toLowerCase() : '';
  return text === 'yes' ? true : text === 'no' ? false : null;
}
function asText(v) {
  return typeof v === 'string' || typeof v === 'number' ? String(v).trim() : '';
}

// Each pair represents one source column. Keep column position and the
// untouched label/value for exceptions, without echoing unrelated data.
function normalizeColumns(columns, config = {}) {
  const buckets = new Map();
  const unmapped = [];
  for (const [index, [label, value]] of columns.entries()) {
    const name = fieldName(label);
    // This is a configuration gate. Never accept an answer as validation.
    if (name === 'legal_reference_policy_validated') continue;
    const source = {column: index + 1, label, value};
    if (!FIELDS.has(name)) {
      unmapped.push(source);
      continue;
    }
    if (!buckets.has(name)) buckets.set(name, []);
    buckets.get(name).push(source);
  }

  const raw = {}, conflicts = {}, sources = {};
  for (const [name, group] of buckets) {
    const values = group.flatMap(({value}) => Array.isArray(value) ? value : [value]);
    // An empty list in a second column cannot cancel the duplicate.
    if (group.length > 1 || values.length > 1) {
      conflicts[name] = values.map(v => String(v).trim());
      sources[name] = group;
    } else if (values.length === 1) {
      raw[name] = values[0];
    }
  }
  const amount = asText(raw.value_usd);
  const parsed = /^(?:\d+(?:\.\d+)?|\.\d+)$/.test(amount) ? Number(amount) : null;
  const request = {
    request_id: asText(raw.request_id),
    business_owner: asText(raw.business_owner),
    type: typeof raw.type === 'string' ? raw.type : null,
    value_usd: Number.isFinite(parsed) ? parsed : null
  };
  for (const name of BOOL_KEYS) request[name] = yesNo(raw[name]);
  request.legal_reference_policy_validated = config.policyValidated === true;
  if (Object.keys(conflicts).length) {
    request.conflicting_inputs = conflicts;
    request.conflict_sources = sources;
  }
  if (unmapped.length) request.unmapped_inputs = unmapped;
  // An opt-in trace for the local reviewer. Do not put regular columns
  // in the routing result or silently copy them into shared logs.
  if (config.includeAudit === true) {
    request.audit = {
      columns: columns.map(([label, value], i) => {
        const name = fieldName(label);
        const field = FIELDS.has(name) ? name : null;
        const status = name === 'legal_reference_policy_validated' ? 'ignored_policy_input'
          : !field ? 'unmapped' : conflicts[field] ? 'conflict' : 'mapped';
        return {column: i + 1, label, value, field, status};
      }),
      normalized: Object.fromEntries([...FIELDS, 'legal_reference_policy_validated']
        .map(field => [field, request[field]]))
    };
  }
  return request;
}

// The amount as it was typed: the text of the one value_usd column, or the number literal that
// run_demo.js read from the file. The route compares these digits with the thresholds, so a long
// decimal just below a threshold is not rounded up to it. Nothing is rounded to cents here.
function enteredUSD(columns, literals = []) {
  const hits = [...columns.entries()].filter(([, [label]]) => fieldName(label) === 'value_usd');
  if (hits.length !== 1) return undefined;
  const [index, [, value]] = hits[0];
  const values = Array.isArray(value) ? value : [value];
  if (values.length !== 1) return undefined;
  const text = typeof values[0] === 'string' ? values[0].trim()
    : typeof values[0] === 'number' && typeof literals[index] === 'string' ? literals[index] : '';
  return /^(?:\d+(?:\.\d+)?|\.\d+)$/.test(text) ? text : undefined;
}

function normalizeRequest(answers, config = {}) {
  const columns = answers && typeof answers === 'object' && !Array.isArray(answers)
    ? Object.entries(answers) : [];
  return normalizeColumns(columns, config);
}

module.exports = {normalizeRequest, normalizeColumns, enteredUSD, BOOL_KEYS};
