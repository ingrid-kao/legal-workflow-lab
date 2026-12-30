"""Rescore the saved synthetic NDA reviews with Python's standard library.
Run from any directory: python3 scripts/score_saved_results.py
This script validates saved outputs; it does not call a model.

The policy file, the reference labels and every saved review must name the same policy, and every
required field must be filled in. Otherwise scoring stops, the screen names the file or the review, the
document and the field, and the three reports stay as they were. A quotation that cannot be checked is
scored as unsupported. It is named on the screen with every other difference from the reference labels.
"""
from pathlib import Path
import csv, hashlib, json, re, sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from quote_check import LABELS, POLICY, check_quote, has_text, reference_problems

ROOT=Path(__file__).resolve().parents[1]
REVIEW_FIELDS=('document_id','policy_id','review_status','risk','issues','human_review_required')
ISSUE_FIELDS=('rule_id','severity','finding','source_locator','source_quote','proposed_action','approval_owner')

class Stop(ValueError):
    """The saved reviews cannot be scored. Holds one line for each thing to correct."""

def load(path):
    name=path.relative_to(ROOT).as_posix()
    if not path.is_file(): raise Stop(f'{name}: the file is missing')
    try: return json.loads(path.read_text(encoding='utf-8'))
    except ValueError as exc: raise Stop(f'{name}: is not valid JSON ({exc})') from exc
def ratio(n,d): return None if d==0 else n/d
def shown(value): return json.dumps(value,ensure_ascii=False)

def check_records(name, reviews, cases, policy):
    """What must be corrected before this batch is counted. An empty list means that it can be scored."""
    if not isinstance(reviews,list): return [f'{name}: is not a list of reviews']
    found=[]; seen=[]
    for n,r in enumerate(reviews,1):
        if not isinstance(r,dict):
            found.append(f'{name} / record {n}: is not a review'); continue
        doc=r.get('document_id'); where=f'{name} / {doc}' if has_text(doc) else f'{name} / record {n}'
        if has_text(doc): seen.append(doc)
        found+=[f'{where}: missing {field}' for field in REVIEW_FIELDS if field not in r]
        found+=[f'{where}: {field} is blank' for field in ('document_id','review_status','risk') if field in r and not has_text(r[field])]
        if 'policy_id' in r and r['policy_id']!=policy['policy_id']:
            found.append(f"{where}: policy_id is {shown(r['policy_id'])}, the policy file has {shown(policy['policy_id'])}")
        if not isinstance(r.get('issues',[]),list):
            found.append(f'{where}: issues is not a list'); continue
        rules=[]
        for k,issue in enumerate(r.get('issues',[]),1):
            if not isinstance(issue,dict):
                found.append(f'{where} / finding {k}: is not a finding'); continue
            rule=issue.get('rule_id'); at=f"{where} / {rule if has_text(rule) else f'finding {k}'}"
            found+=[f'{at}: missing {field}' for field in ISSUE_FIELDS if field not in issue]
            found+=[f'{at}: {field} is blank' for field in ISSUE_FIELDS
                    if field!='source_quote' and field in issue and not has_text(issue[field])]
            if has_text(rule) and rule not in policy['rules']: found.append(f'{at}: is not a rule of the policy')
            if has_text(rule) and rule in rules: found.append(f'{at}: more than one finding under this rule')
            rules.append(rule)
    found+=[f'{name}: {doc} appears more than once' for doc in sorted({d for d in seen if seen.count(d)>1})]
    found+=[f'{name}: {doc} is missing' for doc in sorted(set(cases)-set(seen))]
    found+=[f'{name}: {doc} is not in this set' for doc in sorted(set(seen)-set(cases))]
    return found

def main():
    key=load(ROOT/LABELS); policy=load(ROOT/POLICY)
    problems=reference_problems(policy,key)
    if problems: raise Stop('\n'.join(problems))
    batches=[]; to_correct=[]
    for name,split in [('v1_development','development'),('v2_development','development'),('v2_heldout','heldout')]:
        cases={c['document_id']:c for c in key['cases'] if c['split']==split}
        reviews=load(ROOT/f'evaluation/saved_reviews/{name}.json')
        to_correct+=check_records(name,reviews,cases,policy)
        batches.append((name,cases,reviews))
    sources={}
    for case in key['cases']:
        path=ROOT/case['input_path']; source=path.read_text(encoding='utf-8') if path.is_file() else None
        if source is None: to_correct.append(f"{case['input_path']}: the agreement is missing")
        elif hashlib.sha256(source.encode()).hexdigest()!=case['sha256']: to_correct.append(f"{case['input_path']}: the agreement differs from the reference record")
        sources[case['document_id']]=source
    if to_correct: raise Stop('\n'.join(to_correct))
    all_rows=[]; evidence=[]; summaries=[]; notes=[]
    for name,cases,reviews in batches:
        rows=[]
        for r in reviews:
            case=cases[r['document_id']]; source=sources[r['document_id']]; where=f"{name} / {r['document_id']}"
            sections={f'Section {m.group(1)}':m.group(2) for m in re.finditer(r'^Section (\d+)\. (.*?)(?=^Section \d+\.|\Z)',source,re.M|re.S)}
            expected={x['rule_id']:x for x in case['expected']}
            flags={x['rule_id']:x for x in r['issues']}
            supported=set(); quote_errors=locator_errors=severity_errors=0
            for rule,f in flags.items():
                quote_ok,locator_ok,problem=check_quote(f,source,sections)
                if quote_ok and locator_ok: supported.add(rule)
                quote_errors+=not quote_ok; locator_errors+=not locator_ok
                severity_errors+=rule in expected and f['severity']!=expected[rule]['severity']
                evidence.append({'review':name,'document_id':r['document_id'],'rule_id':rule,'matches_reference_family':rule in expected,'quote_in_source':quote_ok,'quote_in_stated_section':locator_ok,'source_locator':f['source_locator']})
                if problem: notes.append(f'{where} / {rule}: {problem}. Scored as unsupported')
                elif rule in expected and f['source_locator']!=expected[rule]['source_locator']:
                    notes.append(f"{where} / {rule}: quotes {f['source_locator']}, the reference quotes {expected[rule]['source_locator']}. Read both before relying on the match")
                if rule in expected and f['severity']!=expected[rule]['severity']:
                    notes.append(f"{where} / {rule}: severity is {f['severity']}, the reference has {expected[rule]['severity']}")
            matched=set(expected)&supported
            route='RED' if any(x['severity']=='RED' for x in expected.values()) else 'YELLOW' if expected else 'GREEN'
            status='NEED_SOURCE' if 'SOURCE_COMPLETENESS' in expected else 'REVIEW_READY'
            notes+=[f'{where} / {rule}: no supported finding for this reference issue' for rule in expected if rule not in matched]
            if r['risk']!=route: notes.append(f"{where}: risk is {r['risk']}, the reference has {route}")
            if r['review_status']!=status: notes.append(f"{where}: review_status is {r['review_status']}, the reference has {status}")
            if r['human_review_required'] is not True: notes.append(f"{where}: human_review_required is {shown(r['human_review_required'])}, not true")
            row={'review':name,'document_id':r['document_id'],'reference_issues':len(expected),'red_reference_issues':sum(x['severity']=='RED' for x in expected.values()),'returned_findings':len(flags),'supported_matches':len(matched),'extra_under_key':len(flags)-len(matched),'missed_reference_issues':len(set(expected)-matched),'red_misses':sum(expected[x]['severity']=='RED' for x in set(expected)-matched),'unsupported_quotes':quote_errors,'wrong_locations':locator_errors,'severity_differences':severity_errors,'route_differences':int(r['risk']!=route),'status_differences':int(r['review_status']!=status),'human_gate_errors':int(r['human_review_required'] is not True)}
            rows.append(row);all_rows.append(row)
        totals={k:sum(x[k] for x in rows) for k in rows[0] if k not in ['review','document_id']}
        totals.update({'review':name,'documents':len(rows),'precision':ratio(totals['supported_matches'],totals['returned_findings']),'recall':ratio(totals['supported_matches'],totals['reference_issues'])})
        summaries.append(totals)
    out={'scope':'Synthetic evaluation; policy-rule match, source quote and location checks.','counting':'One document_id plus rule_id. Exact source support is required for a match. Extra under key includes supported cross-family overlap; it is not a legal-falsity determination.','review_credit':key['review_credit'],'reviews':summaries}
    (ROOT/'evaluation/results_summary.json').write_text(json.dumps(out,indent=2)+'\n')
    for name,rows in [('document_scores.csv',all_rows),('evidence_checks.csv',evidence)]:
        with (ROOT/'evaluation'/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps(summaries,indent=2))
    if notes: print('\n'.join(['Differences to read before using these scores:']+notes),file=sys.stderr)
    return 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError) as exc:
        print(f'{exc}\nScoring stopped. No reports were refreshed. Correct the lines above and rerun.',file=sys.stderr)
        sys.exit(1)
