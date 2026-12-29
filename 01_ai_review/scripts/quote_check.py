"""The rules shared by score_saved_results.py and run_lab.py. Standard library only.

Before any review is read, reference_problems() looks at the policy file and the reference labels.
Both must name the same policy and hold the fields that scoring needs. Each line it returns gives
the file and the field to correct.

The quotation rule: a finding rests on a quotation when the quotation says something a reader can check, its exact
characters are in the agreement, and they are in the Section named beside it. The rule looks at
words, not at length: "two years" and "60" can be checked; a space, a period or "the" cannot.
Whether the quoted words support the finding is a question for the person who reviews it.
"""
import re

POLICY = "policy/nda_demo_policy.json"
LABELS = "evaluation/reference_labels.json"
CASE_FIELDS = ("document_id", "split", "input_path", "sha256", "expected")
EXPECTED_FIELDS = ("rule_id", "severity", "source_locator")

# English connecting words. A quotation made of nothing else gives a reader nothing to look up.
CONNECTING = frozenset(("a an and any are as at be been but by do does for from has have if in into is it its of on "
                        "no not or shall so such than that the their then there these this those to under upon was were "
                        "which will with").split())


def has_text(value):
    """Text with at least one letter or digit. Spaces, line breaks and punctuation do not fill a field."""
    return isinstance(value, str) and any(c.isalnum() for c in value)


def reference_problems(policy, labels):
    """What must be corrected in the two files before a score can mean anything. An empty list when nothing is wrong."""
    found, named = [], {}
    for path, record, fields in ((POLICY, policy, {"rules": dict}), (LABELS, labels, {"cases": list, "review_credit": dict})):
        if not isinstance(record, dict):
            found.append(f"{path}: is not a JSON object")
            continue
        if "policy_id" not in record:
            found.append(f"{path}: missing policy_id")
        elif has_text(record["policy_id"]):
            named[path] = record["policy_id"]
        else:
            value = record["policy_id"]
            found.append(f"{path}: policy_id is {'null' if value is None else 'blank' if isinstance(value, str) else 'not text'}")
        for field, kind in fields.items():
            if field not in record:
                found.append(f"{path}: missing {field}")
            elif not isinstance(record[field], kind) or not record[field]:
                found.append(f"{path}: {field} is empty or not {'an object' if kind is dict else 'a list'}")
    if len(named) == 2 and named[POLICY] != named[LABELS]:
        found.append(f'{LABELS}: policy_id is "{named[LABELS]}", {POLICY} has "{named[POLICY]}"')
    cases = labels.get("cases") if isinstance(labels, dict) else None
    for n, case in enumerate(cases if isinstance(cases, list) else [], 1):
        doc = case.get("document_id") if isinstance(case, dict) else None
        where = f"{LABELS} / {doc if has_text(doc) else f'case {n}'}"
        if not isinstance(case, dict):
            found.append(f"{where}: is not a JSON object")
            continue
        found += [f"{where}: missing {name}" for name in CASE_FIELDS if name not in case]
        found += [f"{where}: {name} is blank" for name in CASE_FIELDS[:4] if name in case and not has_text(case[name])]
        expected = case.get("expected", [])
        if not isinstance(expected, list) or not all(isinstance(x, dict) for x in expected):
            found.append(f"{where}: expected is not a list of issues")
            continue
        for k, issue in enumerate(expected, 1):
            at = issue.get("rule_id") if has_text(issue.get("rule_id")) else f"issue {k}"
            found += [f"{where} / {at}: missing {name}" for name in EXPECTED_FIELDS if name not in issue]
    return found


def checkable(quote):
    """A number, or a word other than a connecting word or a single letter."""
    if not has_text(quote):
        return False
    return any(any(c.isdigit() for c in word) or (word.casefold() not in CONNECTING and not (len(word) == 1 and word.isascii()))
               for word in re.findall(r"[^\W_]+", quote))


def quoted_in(quote, text):
    """The exact characters, not cut inside a word: "sclosure" is not a quotation of "disclosure"."""
    def inside_word(left, right):
        return (left + right).isascii() and left.isalnum() and right.isalnum()
    at = text.find(quote)
    while at != -1:
        end = at + len(quote)
        if not (at and inside_word(text[at - 1], quote[0])) and not (end < len(text) and inside_word(quote[-1], text[end])):
            return True
        at = text.find(quote, at + 1)
    return False


def check_quote(issue, source, sections):
    """(is it in the agreement, is it in the stated Section, what is wrong with it or None)"""
    quote, place = issue["source_quote"], issue["source_locator"]
    if not checkable(quote):
        return False, False, "source_quote has no words or numbers to check"
    if not quoted_in(quote, source):
        return False, False, "source_quote is not in the agreement"
    if place not in sections:
        return True, False, f"source_locator {place} is not a Section of the agreement"
    if not quoted_in(quote, sections[place]):
        return True, False, f"source_quote is in the agreement but not in {place}"
    return True, True, None
