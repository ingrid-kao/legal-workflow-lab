'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {triage} = require('./triage');
const {normalizeColumns, enteredUSD} = require('./normalize_request');

// Validate the document with the JSON parser. Read top-level members in
// order so that even two identical JSON labels survive the import.
// A number keeps the digits written in the file: literals[i] holds them for column i.
function readColumns(text, literals = []) {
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
        if (member) {
          const entries = Object.entries(JSON.parse('{' + member + '}'));
          const literal = /:\s*(\d+(?:\.\d+)?)\s*$/.exec(member);
          if (literal && entries.length === 1 && typeof entries[0][1] === 'number') literals[columns.length] = literal[1];
          columns.push(...entries);
        }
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
  const literals = [];
  const columns = readColumns(text, literals);
  const request = normalizeColumns(columns, {
    policyValidated: sample || flags.includes('--policy-validated'),
    includeAudit: flags.includes('--audit')
  });
  // Compare the amount as written, the way the Lab page does with the typed text.
  const decision = triage(request, enteredUSD(columns, literals));
  for (const key of ['conflicting_inputs', 'conflict_sources', 'unmapped_inputs', 'audit']) {
    if (request[key]) decision[key] = request[key];
  }
  console.log(JSON.stringify(decision, null, 2));
}

if (require.main === module) main(process.argv.slice(2));
module.exports = {readColumns};
