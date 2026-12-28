'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {triage} = require('./triage');
const {normalizeColumns} = require('./normalize_request');

// Validate the document with the JSON parser. Read top-level members in
// order so that even two identical JSON labels survive the import.
function readColumns(text) {
  const object = JSON.parse(text);
  if (!object || Array.isArray(object) || typeof object !== 'object') {
    throw new TypeError('Expected a JSON object with one entry per form column.');
  }
  const columns = [];
  let level = 0, start = 0;
  for (const token of text.matchAll(/"(?:[^"\\]|\\.)*"|[{}\[\],]/g)) {
    const symbol = token[0];
    if (symbol === '{' || symbol === '[') {
      if (level === 0) start = token.index + 1;
      level++;
    } else {
      if (level === 1 && (symbol === ',' || symbol === '}')) {
        const member = text.slice(start, token.index).trim();
        if (member) columns.push(...Object.entries(JSON.parse('{' + member + '}')));
        start = token.index + 1;
      }
      if (symbol === '}' || symbol === ']') level--;
    }
  }
  return columns;
}

function main(args) {
  const flags = args.filter(s => s.startsWith('--'));
  const files = args.filter(s => !s.startsWith('--'));
  if (files.length > 1 || flags.some(f => !['--policy-validated', '--audit'].includes(f))) {
    throw new Error('Usage: node run_demo.js [--audit] [--policy-validated] [request.json]');
  }
  const sample = files.length === 0;
  const text = fs.readFileSync(sample ? path.join(__dirname, 'demo_request.json') : files[0], 'utf8');
  const request = normalizeColumns(readColumns(text), {
    policyValidated: sample || flags.includes('--policy-validated'),
    includeAudit: flags.includes('--audit')
  });
  const decision = triage(request);
  for (const key of ['conflicting_inputs', 'conflict_sources', 'unmapped_inputs', 'audit']) {
    if (request[key]) decision[key] = request[key];
  }
  console.log(JSON.stringify(decision, null, 2));
}

if (require.main === module) main(process.argv.slice(2));
module.exports = {readColumns};
