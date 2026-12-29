#!/usr/bin/env python3
"""Inspect local synthetic knowledge and escalation records; never execute actions.

Python 3.10+, standard library only. Runs from any working directory.
    python3 check_knowledge.py
    python3 check_knowledge.py --as-of 2027-03-16
    python3 check_knowledge.py --as-of 2027-03-16 --out handoff_2027-03-16
Without options the run rebuilds results/ for November 10, 2026 and writes over the files in it. With
--as-of the screen shows the results for that date, November 10, 2026 included, and nothing is saved.
With --out the files go to a new folder and results/ stays as it is.

Every file carries the evaluation date, the batch, its status against the expected list and a run
number. handoff.json holds the whole result in one file, for sending on its own.

expected_cases.json lists the cases the batch should hold. The files received are compared with it
first: a missing case, a second copy or a file that holds another case is reported by name, and
nothing is renamed, merged or picked. For your own cases write your own list; without one the
results cover the files received and say nothing about missing cases.

Exit code 0: every case passes and nothing is missing from the batch. 1: a case fails, or the batch
is incomplete or empty. 2: the command or the expected list cannot be used.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
AS_OF = date(2026, 11, 10)
REQUIRED = ("id", "received", "channel", "source", "quotes", "known_facts", "fact_support",
            "unknowns", "owner", "owner_role", "next_action", "named_reviewer", "decision")
TEXT_FIELDS = ("received", "channel", "owner", "owner_role", "next_action", "named_reviewer", "decision")
LIST_FIELDS = ("quotes", "known_facts", "fact_support", "unknowns")
AUTHORITY_KEYS = {"disclosure", "export", "approval_to_sign"}
EXPECTED_LIST = "expected_cases.json"
# requested: the system owner has yet to answer. confirmed: the owner has acknowledged the pause.
PRESERVATION_STATUS = ("requested", "confirmed")
# Part of every run number. Change it when a check changes, so that earlier results stay apart.
CHECKS = "2026-12-29"
HANDOFF_FORMAT = "knowledge-checks-1"
NOTE = ("Synthetic records and simulated approvals. Checks verify recorded evidence, not legal "
        "correctness or real identity. No disclosure, export, signing or preservation action is executed.")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fields_once(pairs):
    """A field written twice is an error. json.loads alone would keep the last one without a word."""
    names = [name for name, _ in pairs]
    twice = sorted({name for name in names if names.count(name) > 1})
    if twice:
        raise ValueError(f"field written twice: {', '.join(twice)}")
    return dict(pairs)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=fields_once)


def local_file(root, relative):
    """Reject absolute paths, traversal and symlinks that leave the trusted folder."""
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute():
        raise ValueError("invalid local reference")
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("reference leaves its folder")
    return path


def safe_file(root, relative):
    try:
        path = local_file(root, relative)
        return path if path.is_file() else None
    except (ValueError, OSError):
        return None


def parse_date(value):
    # YYYY-MM-DD only (newer Pythons also read 20261110 and week dates), and a day that exists: 2026-11-31 fails
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("date must be YYYY-MM-DD")
    return date.fromisoformat(value)


def check_articles(knowledge_dir, as_of=AS_OF):
    """Return eligibility and specific reasons. Trusted catalog/approval fixtures are inputs."""
    knowledge = Path(knowledge_dir)
    approval_rows = load_json(knowledge / "approvals.json")
    approvals = {a["approval_id"]: a for a in approval_rows}
    duplicate_approvals = {a["approval_id"] for a in approval_rows
                           if sum(x["approval_id"] == a["approval_id"] for x in approval_rows) != 1}
    results = []
    for entry in load_json(knowledge / "registry.json")["articles"]:
        reasons = []
        article = safe_file(knowledge, entry.get("path"))
        if article is None:
            reasons.append("article file missing or unsafe path")
        elif sha256(article) != entry.get("sha256"):
            reasons.append("text changed since it was registered")
        if entry.get("status") != "approved":
            reasons.append(f"status is {entry.get('status') or 'missing'}")
        owner = (entry.get("owner") or "").strip()
        if not owner:
            reasons.append("no named owner")
        approval_id = entry.get("approval_id") or ""
        approval = approvals.get(approval_id)
        if approval_id in duplicate_approvals:
            reasons.append("approval id is not unique")
        if approval is None:
            reasons.append("no approval record")
        else:
            if (approval.get("article_id"), approval.get("version"), approval.get("article_sha256")) != \
                    (entry.get("id"), entry.get("version"), entry.get("sha256")):
                reasons.append("approval record covers a different version or text")
            if approval.get("source_snapshots") != entry.get("sources"):
                reasons.append("approval record covers different source references")
            approver = (approval.get("approver") or "").strip()
            if not approver or approver.casefold() == owner.casefold():
                reasons.append("approver must be named and must differ from the owner")
        due = None
        if not entry.get("next_review_due"):
            reasons.append("no review date")
        else:
            try:
                due = parse_date(entry["next_review_due"])
                if due < as_of:
                    reasons.append(f"review overdue since {entry['next_review_due']}")
            except ValueError:
                reasons.append("invalid review date")
        try:
            reviewed = parse_date(entry.get("reviewed_on"))
            approved = parse_date((approval or {}).get("approved_on"))
            if reviewed > as_of or approved > as_of:
                reasons.append("future review or approval")
            if reviewed > approved or (due is not None and approved > due):
                reasons.append("invalid review and approval window")
        except ValueError:
            reasons.append("missing or invalid review/approval date")
        if not entry.get("sources"):
            reasons.append("no cited source")
        for source in entry.get("sources", []):
            policy = safe_file(knowledge, source.get("path"))
            if policy is None:
                reasons.append(f"cited source missing or unsafe path: {source.get('path')}")
                continue
            if sha256(policy) != source.get("sha256"):
                reasons.append(f"cited source changed since approval: {source['path']}")
            text = policy.read_text(encoding="utf-8")
            if not source.get("version") or not re.search(
                    rf"\bVersion {re.escape(str(source['version']))}\.", text):
                reasons.append(f"cited source version mismatch: {source['path']}")
            if not source.get("sections"):
                reasons.append(f"no cited sections: {source['path']}")
            for section in source.get("sections", []):
                if not re.search(rf"^## {re.escape(str(section))}\. ", text, re.MULTILINE):
                    reasons.append(f"cited section {section} not found in {source['path']}")
        roles = entry.get("access_roles")
        if not isinstance(roles, list) or not roles or any(not isinstance(x, str) or not x.strip() for x in roles):
            reasons.append("no valid access roles")
        results.append({"id": entry["id"], "title": entry["title"], "version": entry["version"],
                        "status": entry.get("status"), "eligible": not reasons,
                        "access_roles": roles if isinstance(roles, list) else [], "reasons": reasons})
    return results


def eligible_for(article_results, article_id, role):
    return any(r["id"] == article_id and r["eligible"] and role in r["access_roles"] for r in article_results)


def is_blank(value):
    """True for a missing value, text of spaces only, and an empty list or object."""
    return value is None or (isinstance(value, str) and not value.strip()) or \
        (isinstance(value, (list, dict)) and not value)


def text_of(value):
    return value.strip() if isinstance(value, str) else ""


def as_written(value):
    """A recorded value with its quotation marks, so that spaces and hidden characters can be seen."""
    return json.dumps(value, ensure_ascii=not isinstance(value, str) or not value.isprintable())


def bare_id(value):
    """A case number without spaces and hidden characters, with every dash written as a hyphen."""
    return "".join("-" if unicodedata.category(c) == "Pd" else c for c in unicodedata.normalize("NFKC", value)
                   if unicodedata.category(c) not in ("Cf", "Cc") and not c.isspace())


def id_key(value):
    """Two case numbers that a reader would take for the same one have the same key."""
    return bare_id(value).casefold()


def load_expected(path):
    """The list of cases a batch should hold, or None when there is no list. An unusable list is an error."""
    path = Path(path)
    if not path.is_file():
        return None
    data = load_json(path)
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"{path.name} lists no cases")
    if any(not isinstance(c, dict) or not text_of(c.get("file")) or not text_of(c.get("id")) for c in cases):
        raise ValueError(f"{path.name}: every case needs a file name and a case number")
    for field in ("file", "id"):
        keys = [id_key(c[field]) for c in cases]
        repeated = sorted({c[field] for c in cases if keys.count(id_key(c[field])) > 1})
        if repeated:
            raise ValueError(f"{path.name} lists a {field} twice: {', '.join(repeated)}")
    return data


def read_cases(escalations_dir):
    """Every .json file in the folder, in name order, as received. One that cannot be read keeps its place."""
    cases = []
    for path in sorted(Path(escalations_dir).glob("*")):
        if path.suffix.casefold() != ".json" or path.name.startswith(".") or not path.is_file():
            continue
        try:
            record = load_json(path)
            error = None if isinstance(record, dict) else "is not a case record"
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            record, error = None, "cannot be read as a JSON record"
        except ValueError as exc:
            record, error = None, str(exc)
        cases.append({"file": path.name, "record": {} if error else record, "error": error})
    return cases


def file_notes(received, expected=None):
    """What is wrong with each file received, before its content is judged. Two files under one case number
    are both reported; which of them is right is for a person to say."""
    notes = {item["file"]: [item["error"]] if item["error"] else [] for item in received}
    holders = {}
    for item in received:
        value = item["record"].get("id")
        if item["error"]:
            continue
        if not text_of(value):
            notes[item["file"]].append(f"case number is blank, recorded as {as_written(value)}")
            continue
        holders.setdefault(id_key(value), []).append(item["file"])
        if value != bare_id(value):
            notes[item["file"]].append(f"case number holds a space or an unusual character: {as_written(value)}")
    for item in received:
        others = [f for f in holders.get(id_key(text_of(item["record"].get("id"))), []) if f != item["file"]]
        if others:
            notes[item["file"]].append(f"case number {bare_id(item['record']['id'])} is also in {', '.join(others)}")
    if expected is None:
        return notes
    listed = {c["file"]: c for c in expected["cases"]}
    for item in received:
        case, value, mine = listed.get(item["file"]), item["record"].get("id"), notes[item["file"]]
        if case is None:
            mine.append("file is not on the expected list")
        elif text_of(value):
            source = item["record"].get("source")
            source = source if isinstance(source, dict) else {}
            if id_key(value) != id_key(case["id"]):
                mine.append(f"file holds case {bare_id(value)}, the expected list has {case['id']}")
            elif bare_id(value) != case["id"]:
                mine.append(f"case number is written {as_written(value)}, the expected list has {case['id']}")
            elif (source.get("path"), source.get("sha256")) != (case.get("source_path"), case.get("source_sha256")):
                mine.append("source differs from the expected list")
    return notes


def check_batch(received, expected=None):
    """Is this the whole batch? complete is None when no list says what the batch should hold."""
    held = {id_key(text_of(item["record"].get("id"))) for item in received}
    cases = expected["cases"] if expected else []
    missing = [c["id"] for c in cases if id_key(c["id"]) not in held]
    findings = [f"missing case {c['id']}, expected in {c['file']}" for c in cases if c["id"] in missing]
    if not received:
        findings.append("no case files received")
    findings += [f"{name}: {note}" for name, notes in file_notes(received, expected).items() for note in notes]
    return {"batch_id": (expected or {}).get("batch_id"), "expected": len(cases) if expected else None,
            "received": len(received), "complete": False if findings else True if expected else None,
            "missing": missing, "findings": findings}


def coverage(batch):
    """Batch status in words, for a reader who has one result file and nothing else."""
    if not batch["received"]:
        return "no case files received"
    if batch["expected"] is None:
        return "no expected list: these are the files received, and a missing case cannot be detected"
    return "every expected case was received" if batch["complete"] else "the files received do not match the expected list"


def run_number(root, as_of, expected, received):
    """The same date, list, records and checks give the same number, and a change to any of them gives
    another. Files with the same run number belong together."""
    root, seen = Path(root), hashlib.sha256()

    def add(name, value):
        seen.update(json.dumps([name, value], ensure_ascii=False, sort_keys=True).encode("utf-8"))

    def add_file(folder, relative):
        path = safe_file(folder, relative)
        add(str(relative), sha256(path) if path else None)

    add("checks", CHECKS), add("as_of", as_of.isoformat()), add("expected", expected)
    for name in ("registry.json", "approvals.json"):
        add_file(root / "knowledge", name)
    for entry in load_json(root / "knowledge" / "registry.json")["articles"]:
        for relative in [entry.get("path")] + [s.get("path") for s in entry.get("sources") or []]:
            add_file(root / "knowledge", relative)
    for item in received:
        add_file(root / "escalations", item["file"])
        source = item["record"].get("source")
        add_file(root / "escalations", source.get("path") if isinstance(source, dict) else None)
    return seen.hexdigest()[:16]


def check_preservation(record, required=False):
    """Only for a case on the preservation path. A status is taken as written; any other spelling goes back."""
    preservation = record.get("preservation")
    if preservation is None and not required:
        return []
    if not isinstance(preservation, dict) or not preservation:
        return ["missing preservation record"]
    problems = []
    status, confirmed = preservation.get("status"), preservation.get("system_owner_confirmation")
    if status not in PRESERVATION_STATUS:
        problems.append(f"preservation status must be requested or confirmed, recorded as {as_written(status)}")
    if not isinstance(confirmed, bool):
        problems.append(f"system_owner_confirmation must be true or false, recorded as {as_written(confirmed)}")
    if text_of(status).casefold() == "confirmed" and confirmed is not True:
        problems.append("preservation completion lacks system-owner confirmation")
    if status == "requested" and confirmed is True:
        problems.append("the system owner has confirmed but the status is still requested")
    if is_blank(preservation.get("requested_action")):
        problems.append("missing preservation requested_action")
    if preservation.get("legal_duty_determined") is not False:
        problems.append("intake must not determine the legal preservation duty")
    return problems


def check_fields(record):
    """Required fields hold text or a list with content. A space or an empty entry does not count."""
    problems = [f"missing {field}" for field in REQUIRED if field != "id" and is_blank(record.get(field))]
    problems += [f"{field} is not text" for field in TEXT_FIELDS
                 if not is_blank(record.get(field)) and not isinstance(record[field], str)]
    for field in LIST_FIELDS:
        entries = record.get(field)
        if is_blank(entries):
            continue
        if not isinstance(entries, list):
            problems.append(f"{field} is not a list")
        elif any(is_blank(x) or not isinstance(x, dict if field == "fact_support" else str) for x in entries):
            problems.append(f"{field} has a blank or unusable entry")
    return problems


def entries_of(record, field, kind=str):
    value = record.get(field)
    return [x for x in value if isinstance(x, kind)] if isinstance(value, list) else []


def check_escalations(escalations_dir, article_results, as_of=AS_OF, expected=None):
    """Check packet integrity, source quotation and guidance; never grant authority."""
    folder = Path(escalations_dir)
    received = read_cases(folder)
    notes = file_notes(received, expected)
    on_preservation_path = {id_key(c["id"]) for c in (expected or {}).get("cases", []) if c.get("preservation_record")}
    results = []
    for item in received:
        record, problems = item["record"], list(notes[item["file"]])
        owner, reviewer = text_of(record.get("owner")), text_of(record.get("named_reviewer"))
        distinct_reviewer = bool(owner and reviewer and reviewer.casefold() != owner.casefold())
        if not item["error"]:
            problems += check_fields(record)
            if text_of(record.get("received")):
                try:
                    if parse_date(record["received"]) > as_of:
                        problems.append("received after the evaluation date")
                except ValueError:
                    problems.append("received is not a real date in YYYY-MM-DD form")
            source = record.get("source") if isinstance(record.get("source"), dict) else {}
            quotes = entries_of(record, "quotes")
            message = safe_file(folder, source.get("path"))
            text = ""
            if message is None:
                problems.append("source file missing or unsafe path")
            else:
                if sha256(message) != source.get("sha256"):
                    problems.append("source changed since the record was made")
                text = message.read_text(encoding="utf-8")
                for quote in quotes:
                    if not quote.strip() or quote not in text:
                        problems.append(f"quote not found in source: {quote}")
            supports = entries_of(record, "fact_support", dict)
            for fact in entries_of(record, "known_facts"):
                matches = [s for s in supports if s.get("fact") == fact]
                if len(matches) != 1 or not text_of(matches[0].get("quote")) or matches[0]["quote"] not in text \
                        or matches[0]["quote"] not in quotes:
                    problems.append(f"fact lacks one exact registered source quote: {fact}")
            if not distinct_reviewer:
                problems.append("the named reviewer must differ from the owner")
            authority = record.get("authority_granted")
            if not isinstance(authority, dict) or set(authority) != AUTHORITY_KEYS:
                problems.append("authority schema incomplete or contains unknown permissions")
            if isinstance(authority, dict):
                granted = sorted(k for k, v in authority.items() if v is not False)
                if granted:
                    problems.append("grants authority: " + ", ".join(granted))
            if set(entries_of(record, "known_facts")) & set(entries_of(record, "unknowns")):
                problems.append("a statement is listed as both known and unknown")
            guidance = record.get("guidance_used", [])
            if not isinstance(guidance, list):
                problems.append("guidance_used is not a list")
            for article_id in guidance if isinstance(guidance, list) else []:
                if not eligible_for(article_results, article_id, record.get("owner_role")):
                    problems.append(f"relies on {article_id}, which is not eligible for {record.get('owner_role')}")
            problems += check_preservation(record, id_key(text_of(record.get("id"))) in on_preservation_path)
        preservation = record.get("preservation") if isinstance(record.get("preservation"), dict) else {}
        results.append({"file": item["file"], "id": record.get("id"), "ok": not problems,
                        "named_review_gate": distinct_reviewer,
                        "guidance_used": record.get("guidance_used", []), "problems": problems,
                        "preservation_status": preservation.get("status"),
                        "system_owner_confirmation": preservation.get("system_owner_confirmation"),
                        "action_authorized": False})
    return results


def run(root=HERE, as_of=AS_OF, expected=None):
    """Evaluate one batch. expected: a list read with load_expected(); by default the one in the folder."""
    root = Path(root)
    expected = load_expected(root / EXPECTED_LIST) if expected is None else expected
    articles = check_articles(root / "knowledge", as_of)
    escalations = check_escalations(root / "escalations", articles, as_of, expected)
    received = read_cases(root / "escalations")
    batch = check_batch(received, expected)
    stamp = {"as_of": as_of.isoformat(), "batch_id": batch["batch_id"]}
    run_id = {"run_id": run_number(root, as_of, expected, received)}
    status = {"batch": {**{k: batch[k] for k in ("expected", "received", "complete", "missing")}, "coverage": coverage(batch)}}
    summary = {**stamp, **run_id, "articles_checked": len(articles),
               "eligible_articles": [a["id"] for a in articles if a["eligible"]],
               "blocked_articles": {a["id"]: a["reasons"] for a in articles if not a["eligible"]},
               "batch": {**status["batch"], "findings": batch["findings"]},
               "escalations_checked": len(escalations),
               "escalations_passing": sum(e["ok"] for e in escalations),
               "escalations_failing": [{k: e[k] for k in ("file", "id", "problems")}
                                       for e in escalations if not e["ok"]],
               "named_review_gates": sum(e["named_review_gate"] for e in escalations), "note": NOTE}
    return {"summary": summary, "articles": [{**a, **stamp, **run_id, **status} for a in articles],
            "escalations": [{**e, **stamp, **run_id, **status} for e in escalations],
            "handoff": {"format": HANDOFF_FORMAT, **summary, "action_authorized": False,
                        "articles": articles, "escalations": escalations}}


def write_results(result, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, key in (("summary.json", "summary"), ("article_checks.json", "articles"),
                      ("escalation_checks.json", "escalations"), ("handoff.json", "handoff")):
        (out / name).write_text(json.dumps(result[key], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def new_folder(name):
    """A folder that holds nothing yet, so that saved results are never written over."""
    path = Path(name)
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError(f"--out needs a new or empty folder: {name}")
    return path


def parse_command(argv):
    """The date as asked for, or None when the command names no date, and the folder for --out."""
    as_of, out, rest = None, None, list(argv[1:])
    while rest:
        flag = rest.pop(0)
        if flag == "--as-of" and rest and as_of is None:
            as_of = parse_date(rest.pop(0))
        elif flag == "--out" and rest and out is None:
            out = new_folder(rest.pop(0))
        else:
            raise ValueError("expected --as-of YYYY-MM-DD, --out NEW_FOLDER or both")
    return as_of, out


def report(result):
    """The lines for the screen: date, batch, and every blocked article and failing case with its reasons."""
    s, batch = result["summary"], result["summary"]["batch"]
    lines = [f"as of {s['as_of']}: eligible articles {', '.join(s['eligible_articles']) or 'none'}"]
    lines += [f"  blocked {k}: {'; '.join(reasons)}" for k, reasons in s["blocked_articles"].items()]
    if batch["expected"] is None:
        lines.append(f"batch: no expected list, {batch['received']} received; missing cases are not detected")
    else:
        lines.append(f"batch {s['batch_id'] or 'without a name'}: {batch['expected']} expected, "
                     f"{batch['received']} received, {'complete' if batch['complete'] else 'does not match the list'}")
    lines += [f"  {x}" for x in batch["findings"] if x.startswith(("missing case ", "no case files"))]
    lines.append(f"escalations: {s['escalations_passing']} of {s['escalations_checked']} pass; "
                 f"{s['named_review_gates']} keep a named review gate")
    lines += [f"  {e['file']} ({text_of(e['id']) or 'no case number'}): {'; '.join(e['problems'])}"
              for e in s["escalations_failing"]]
    return lines


def main(argv):
    try:
        as_of, out = parse_command(argv)
        result = run(HERE, as_of or AS_OF)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    # Naming a date never writes over saved results, not even the date they were made for.
    if out is not None:
        write_results(result, out)
        saved = f"saved in {out}; handoff.json holds the whole result in one file"
    elif as_of is None:
        write_results(result, HERE / "results")
        saved = "results/ rebuilt: the files there were written over"
    else:
        saved = "nothing saved; add --out NEW_FOLDER to keep these results"
    print("\n".join(report(result) + [saved]))
    s = result["summary"]
    passed = s["escalations_checked"] and s["escalations_passing"] == s["escalations_checked"]
    return 0 if passed and s["batch"]["complete"] is not False else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
