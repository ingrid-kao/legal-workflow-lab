#!/usr/bin/env python3
"""Build the contract operations sample database and six query exports."""

from __future__ import annotations

import argparse
import csv
from contextlib import ExitStack
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CONTRACT_COLUMNS = [
    "contract_id", "contract_type", "counterparty", "business_owner", "value_usd",
    "risk_trigger", "stage", "next_action", "approval_due", "target_signature",
    "actual_signature", "renewal_date", "notice_days", "notice_basis",
    "notice_method", "notice_source_verified", "coi_required", "coi_expiry",
    "coi_evidence", "entity_verified", "signature_authority", "template_unchanged",
    "personal_data", "controlled_technology", "other_red_flag", "reviewer_check",
    "source_locator", "review_notes", "expected_rag",
]
OBLIGATION_COLUMNS = [
    "obligation_id", "contract_id", "milestone", "description", "owner",
    "planned_date", "actual_date", "budget_usd", "committed_usd", "actual_cost_usd",
    "invoice_number", "invoiced_usd", "paid_usd", "acceptance_required",
    "acceptance_evidence", "reviewer_check", "source_locator",
]
CALENDAR_COLUMNS = [
    "compliance_id", "entity", "jurisdiction", "obligation", "owner", "planned_due",
    "completed_date", "source", "reviewer_check",
]
MONEY_FIELDS = {
    "value_usd", "budget_usd", "committed_usd", "actual_cost_usd",
    "invoiced_usd", "paid_usd",
}
DATE_FIELDS = {
    "approval_due", "target_signature", "actual_signature", "renewal_date",
    "coi_expiry", "planned_date", "actual_date", "planned_due", "completed_date",
}
NULL_CSV = "\\N"
OBLIGATION_MONEY = ("budget_usd", "committed_usd", "actual_cost_usd", "invoiced_usd", "paid_usd")
# The reports read option fields through comparison copies (schema.sql): white space around an
# entry and its letter case are ignored, nothing else. The same reading is repeated here so the
# builder can name the entries it could not match and check the reports independently.
REVIEW_WHITESPACE = "".join(map(chr, (
    9, 10, 11, 12, 13, 32, 133, 160, 5760, 8192, 8193, 8194, 8195, 8196, 8197,
    8198, 8199, 8200, 8201, 8202, 8232, 8233, 8239, 8287, 12288, 8203, 65279)))
ASCII_LOWER = {code: code + 32 for code in range(65, 91)}
YES_NO = ("Yes", "No")
# Fields with a closed list of options: any other entry is unknown and is held for review.
CLOSED_OPTIONS = {
    "contracts": {
        "type": ("NDA", "SaaS", "Services", "Hardware supply", "Equipment", "Lease", "Subcontract"),
        "risk_trigger": ("None", "Nonstandard term", "Residuals", "Personal data", "Shared-model training",
                         "Controlled technology", "Sanctions alert", "Export-control alert",
                         "Unlimited liability", "Exclusivity", "Noncompete"),
        "coi_required": YES_NO, "entity_verified": YES_NO, "signature_authority": YES_NO,
        "template_unchanged": YES_NO, "personal_data": YES_NO, "controlled_technology": YES_NO,
        "other_red_flag": YES_NO, "reviewer_check": ("Verified", "Pending"),
    },
    "obligations": {
        "milestone": ("Acceptance", "Payment", "Invoice", "Delivery"),
        "acceptance_required": YES_NO,
    },
}
# Fields where the reports test for particular entries and accept any other text as it stands.
TESTED_OPTIONS = {
    "contracts": {"stage": ("Signed",), "notice_basis": ("Calendar",), "notice_source_verified": YES_NO,
                  "coi_evidence": ("Verified", "Missing")},
    "obligations": {"acceptance_evidence": ("Verified",)},
}
RECORD_KEYS = {"contracts": "contract_id", "obligations": "obligation_id"}
# Fields the schema requires. A null here stops the build with the record and field named.
REQUIRED_FIELDS = {
    "contracts": ("contract_id", "type", "counterparty", "business_owner", "stage", "source_locator", "expected_rag"),
    "obligations": ("obligation_id", "contract_id", "milestone", "description", "owner", "source_locator"),
    "compliance_calendar": ("compliance_id", "entity", "jurisdiction", "obligation", "owner", "source"),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def option(value) -> str:
    """Return the comparison copy of an option entry, as schema.sql builds it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        value = int(value)  # SQLite stores a JSON true or false as 1 or 0
    return str(value).strip(REVIEW_WHITESPACE).translate(ASCII_LOWER)


def review_options(data: dict) -> tuple[list[str], list[str]]:
    """List entries that match no option, and entries matched only after ignoring space or case."""
    unknown, cleaned = [], []
    for table, key in RECORD_KEYS.items():
        for row in data[table]:
            for group, closed in ((CLOSED_OPTIONS, True), (TESTED_OPTIONS, False)):
                for field, options in group[table].items():
                    if field not in row:
                        continue
                    if field == "template_unchanged" and option(row.get("type")) != "nda":
                        continue  # read for NDAs only
                    entered = row[field]
                    match = next((item for item in options if option(item) == option(entered)), None)
                    label = f"{row.get(key)}.{field}"
                    if match is None:
                        if closed:
                            unknown.append(f"{label}: missing" if option(entered) == ""
                                           else f"{label}: {json.dumps(entered, ensure_ascii=True)}")
                    elif entered != match:
                        cleaned.append(f"{label}: {json.dumps(entered, ensure_ascii=True)} read as {match}")
    return unknown, cleaned


def cent_references(raw: bytes, obligations: list[dict]) -> dict[str, dict[str, int | None]]:
    """Compute independent cent references from the exact JSON numbers."""
    references = {}
    # Keep the ordinary JSON types for the rest of the register, including notice_days.
    exact_rows = json.loads(raw, parse_float=Decimal)["obligations"]
    for row, imported in zip(exact_rows, obligations, strict=True):
        identifier = row["obligation_id"]
        cents = {}
        for key in OBLIGATION_MONEY:
            if key not in row:
                raise ValueError(f"{identifier}: missing {key}. Use null for an unknown value.")
            value = row[key]
            if value is None:
                cents[key] = None
                continue
            amount = Decimal(value)
            # Do not invent a rounding policy for fractional cents or silently
            # saturate SQLite's signed integer conversion.
            if (not amount.is_finite() or amount.copy_abs() > Decimal("92233720368547758.07")
                    or amount != amount.quantize(Decimal("0.01"))):
                raise ValueError(f"{identifier}.{key}: enter a USD amount in whole cents within SQLite range")
            if amount != Decimal(str(imported[key])):
                raise ValueError(f"{identifier}.{key}: import would lose cents")
            cents[key] = int(amount * 100)

        def difference(first: str, second: str) -> int | None:
            if cents[first] is None or cents[second] is None:
                return None
            result = cents[first] - cents[second]
            if not -(2**63) <= result < 2**63:
                raise ValueError(f"{identifier}: {first} less {second} exceeds the integer cent range")
            return result

        references[identifier] = {
            "balance": difference("invoiced_usd", "paid_usd"),
            "over_budget": difference("actual_cost_usd", "budget_usd"),
        }
    return references


def load_source(path: Path) -> tuple[dict, str, dict[str, str], dict[str, dict[str, int | None]]]:
    raw = path.read_bytes()
    data = json.loads(raw)
    required = {"metadata", "contracts", "obligations", "compliance_calendar"}
    if set(data) != required:
        raise ValueError(f"Source top-level keys must be {sorted(required)}")
    meta = data["metadata"]
    if meta.get("fictional") is not True:
        raise ValueError("This public demo builder accepts only explicitly fictional datasets.")
    if meta.get("currency") != "USD":
        raise ValueError("The demonstration uses USD only; no exchange rate is inferred.")
    for section in ("contracts", "obligations", "compliance_calendar"):
        if not isinstance(data[section], list):
            raise ValueError(f"{section} must be a list")
        for row in data[section]:
            for key, value in row.items():
                if key in DATE_FIELDS and value is not None:
                    if not isinstance(value, str) or dt.date.fromisoformat(value).isoformat() != value:
                        raise ValueError(f"Invalid ISO date in {section}.{key}: {value!r}")
                if key in MONEY_FIELDS and value is not None:
                    if isinstance(value, bool) or not isinstance(value, (int, float)):
                        raise ValueError(f"Money must be a JSON number or null, not {value!r}")
                # Every other field except notice_days is text. A number or true/false would be stored
                # as different text than was entered, so name it here instead of failing a later check.
                if key not in MONEY_FIELDS and key != "notice_days" and value is not None and not isinstance(value, str):
                    label = row.get(REQUIRED_FIELDS[section][0]) or section
                    raise ValueError(f"{label}.{key}: enter text in quotation marks or null, not {json.dumps(value)}")
        for row in data[section]:
            for field in REQUIRED_FIELDS[section]:
                if field in row and row[field] is None:
                    label = row.get(REQUIRED_FIELDS[section][0]) or section
                    raise ValueError(f"{label}.{field}: a value is required here. Null is not accepted.")
    # Check the JSON types before binding values to SQLite. In Python, bool
    # is a subclass of int. Only an explicit integer zero is a zero-day term.
    for table, key, fields in [
        ("contracts", "contract_id", ("notice_days", "notice_method")),
        ("obligations", "obligation_id", ("invoice_number",)),
    ]:
        for row in data[table]:
            for field in fields:
                if field not in row:
                    raise ValueError(f"{row.get(key, table)}: missing {field}. Use null for an unknown value.")
    exceptions = {}
    for row in data["contracts"]:
        days = row["notice_days"]
        renewal = row["renewal_date"]
        latest = dt.date.fromisoformat(renewal) if renewal else dt.date.max
        if days is not None and (type(days) is not int or not 0 <= days <= (latest - dt.date.min).days):
            try:
                exceptions[row["contract_id"]] = json.dumps(days, allow_nan=False)
            except ValueError as exc:
                raise ValueError(f"{row['contract_id']}: invalid JSON value for notice_days") from exc
    return data, sha256_bytes(raw), exceptions, cent_references(raw, data["obligations"])


def insert_rows(connection: sqlite3.Connection, table: str, columns: list[str], rows: list[dict]) -> None:
    # Names come only from the fixed schema mapping above, never arbitrary JSON.
    placeholders = ",".join("?" for _ in columns)
    sql = f'INSERT INTO "{table}" ({",".join(columns)}) VALUES ({placeholders})'
    prepared = []
    for row in rows:
        mapped = dict(row)
        if table == "contracts":
            mapped["contract_type"] = mapped.pop("type")
        if set(mapped) != set(columns):
            raise ValueError(f"Unexpected or missing columns for {table}: {set(mapped) ^ set(columns)}")
        prepared.append(tuple(mapped[column] for column in columns))
    connection.executemany(sql, prepared)


def named_queries(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^-- name: ([A-Za-z0-9_]+)\s*$", text)
    queries = []
    for index in range(1, len(blocks), 2):
        name, statement = blocks[index], blocks[index + 1].strip()
        if not statement or not re.match(r"^(SELECT|WITH)\b", statement, re.IGNORECASE):
            raise ValueError(f"Named query {name} is not a read-only SELECT/WITH statement")
        queries.append((name, statement))
    if len(queries) != 6 or len({name for name, _ in queries}) != 6:
        raise ValueError("Exactly six uniquely named queries are required")
    return queries


def run_queries(connection: sqlite3.Connection, output: Path, queries: list[tuple[str, str]]) -> dict:
    results = {}
    for name, sql in queries:
        cursor = connection.execute(sql)
        columns = [column[0] for column in cursor.description]
        records = [dict(row) for row in cursor.fetchall()]
        target = output / f"{name}.csv"
        with target.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            for row in records:
                writer.writerow([NULL_CSV if row[column] is None else row[column] for column in columns])
        results[name] = {"columns": columns, "rows": records, "export": target.name}
    return results


def write_share_copies(output: Path, results: dict, as_of: str) -> list[str]:
    """Write <query>_as_of_<date>.csv copies with the reporting date in the file name and the first column.

    The standard query CSVs are left unchanged. A copy with no data rows still carries the date
    in its name and header row, so a forwarded file keeps its reporting date.
    """
    names = []
    for name, result in results.items():
        target = output / f"{name}_as_of_{as_of}.csv"
        with target.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["as_of_date"] + result["columns"])
            for row in result["rows"]:
                writer.writerow([as_of] + [NULL_CSV if row[column] is None else row[column] for column in result["columns"]])
        names.append(target.name)
    return names


def verify(connection: sqlite3.Connection, data: dict, results: dict, frozen_checks: bool,
           as_of: str, references: dict[str, dict[str, int | None]], queries: dict[str, str]) -> dict:
    checks = []

    def check(name: str, condition: bool, actual, expected) -> None:
        checks.append({"name": name, "passed": bool(condition), "actual": actual, "expected": expected})

    counts = {
        table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        for table in ("contracts", "obligations", "compliance_calendar")
    }
    for table in counts:
        check(f"source_row_count_{table}", counts[table] == len(data[table]), counts[table], len(data[table]))
    fk = [tuple(row) for row in connection.execute("PRAGMA foreign_key_check")]
    check("foreign_key_integrity", not fk, fk, [])
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    check("sqlite_integrity", integrity == "ok", integrity, "ok")

    # Verify the exact imported values, including None versus empty string.
    for table, cols, key in [
        ("contracts", CONTRACT_COLUMNS, "contract_id"),
        ("obligations", OBLIGATION_COLUMNS, "obligation_id"),
        ("compliance_calendar", CALENDAR_COLUMNS, "compliance_id"),
    ]:
        actual_rows = {row[key]: dict(row) for row in connection.execute(f"SELECT * FROM {table}")}
        # Include quarantined source values in the exact-value comparison.
        if table == "contracts":
            for identifier, original in connection.execute(
                "SELECT contract_id, original_json FROM notice_day_exceptions"
            ):
                if actual_rows[identifier]["notice_days"] is not None:
                    raise ValueError(f"{identifier}: unverified notice_days entered the calculation")
                actual_rows[identifier]["notice_days"] = json.loads(original)
        expected_rows = {}
        for raw in data[table]:
            mapped = dict(raw)
            if table == "contracts":
                mapped["contract_type"] = mapped.pop("type")
            expected_rows[mapped[key]] = mapped
        check(f"exact_source_values_{table}", actual_rows == expected_rows,
              "all source values preserved" if actual_rows == expected_rows else "mismatch", "all source values preserved")

    # q06 reports exceptions only. A missing input, an overpayment or a cost above budget must be
    # present. Any other reported row must still carry the correct signed differences.
    reported = {row["obligation_id"]: row for row in results["q06_budget_invoice_exceptions"]["rows"]}
    balance_errors, budget_errors = [], []
    for identifier, reference in references.items():
        row = reported.get(identifier)
        for column, reason, expected, errors, flag_when in (
            ("invoiced_less_paid_usd", "PAYMENT ABOVE INVOICE", reference["balance"], balance_errors, lambda cents: cents < 0),
            ("actual_over_budget_usd", "ACTUAL COST ABOVE BUDGET", reference["over_budget"], budget_errors, lambda cents: cents > 0),
        ):
            must_flag = expected is not None and flag_when(expected)
            if row is None:
                if expected is None or must_flag:
                    errors.append(identifier)
                continue
            amount = row[column]
            actual = None if amount is None else Decimal(str(amount)) * 100
            if actual != expected or (reason in row["exception_reasons"]) != must_flag:
                errors.append(identifier)
    check("q06_invoice_balances_and_payment_flags", not balance_errors, balance_errors, [])
    check("q06_cost_over_budget_in_whole_cents", not budget_errors, budget_errors, [])

    # Read the option fields a second time, here in Python, and compare with what the SQL listed.
    # An entry that matches no option must appear in its report. It is never dropped as a No.
    def listed(name: str, key: str) -> set:
        return {row[key] for row in results[name]["rows"]}

    expected_q03 = set()
    for row in data["contracts"]:
        required = option(row["coi_required"])
        if required not in ("yes", "no") or (required == "yes" and (
                option(row["coi_evidence"]) != "verified" or row["coi_expiry"] is None or row["coi_expiry"] < as_of)):
            expected_q03.add(row["contract_id"])
    actual_q03 = listed("q03_coi_missing_or_expired", "contract_id")
    check("q03_rows_match_independent_reading", actual_q03 == expected_q03,
          sorted(actual_q03 ^ expected_q03), [])

    expected_q04 = {
        row["obligation_id"] for row in data["obligations"]
        if option(row["milestone"]) not in ("invoice", "delivery")
        and row["planned_date"] is not None and row["planned_date"] < as_of
        and (row["actual_date"] is None or row["actual_date"] > as_of)
    }
    actual_q04 = listed("q04_overdue_acceptance_payment_milestones", "obligation_id")
    check("q04_rows_match_independent_reading", actual_q04 == expected_q04,
          sorted(actual_q04 ^ expected_q04), [])

    expected_q06, acceptance_errors = set(), []
    for row in data["obligations"]:
        identifier, reference = row["obligation_id"], references[row["obligation_id"]]
        money = {key: row[key] for key in OBLIGATION_MONEY}
        moved = any(money[key] is not None and money[key] > 0 for key in ("invoiced_usd", "paid_usd"))
        required = option(row["acceptance_required"])
        confirm = required not in ("yes", "no") and moved
        unverified = required == "yes" and option(row["acceptance_evidence"]) != "verified" and moved
        blank_number = (money["invoiced_usd"] is not None and money["invoiced_usd"] > 0
                        and option(row["invoice_number"]) == "")
        if (None in money.values() or confirm or unverified or blank_number
                or (reference["over_budget"] or 0) > 0 or (reference["balance"] or 0) < 0
                or (money["committed_usd"] is not None and money["budget_usd"] is not None
                    and money["committed_usd"] > money["budget_usd"])
                or (money["invoiced_usd"] is not None and money["committed_usd"] is not None
                    and money["invoiced_usd"] > money["committed_usd"])):
            expected_q06.add(identifier)
        reasons = reported.get(identifier, {}).get("exception_reasons", "")
        if (("CONFIRM WHETHER ACCEPTANCE IS REQUIRED" in reasons) != confirm
                or ("ACCEPTANCE EVIDENCE NOT VERIFIED" in reasons) != unverified):
            acceptance_errors.append(identifier)
    check("q06_rows_match_independent_reading", set(reported) == expected_q06,
          sorted(set(reported) ^ expected_q06), [])
    check("q06_acceptance_reasons_match_independent_reading", not acceptance_errors, acceptance_errors, [])

    computed_counts = dict(connection.execute("SELECT computed_rag, count(*) FROM v_contract_risk GROUP BY computed_rag"))
    mismatches = [dict(row) for row in connection.execute(
        "SELECT contract_id, computed_rag, expected_rag FROM v_contract_risk WHERE computed_rag <> expected_rag"
    )]
    check("computed_rag_matches_reference_labels", not mismatches, mismatches, [])
    values = dict(connection.execute(
        "SELECT sum(value_usd) AS known_sum_usd, count(value_usd) AS known_values, "
        "sum(CASE WHEN value_usd IS NULL THEN 1 ELSE 0 END) AS missing_values FROM contracts"
    ).fetchone())
    known_amounts = [row["value_usd"] for row in data["contracts"] if row["value_usd"] is not None]
    expected_known_sum = sum(known_amounts) if known_amounts else None
    check("known_value_sum_matches_source", values["known_sum_usd"] == expected_known_sum,
          values["known_sum_usd"], expected_known_sum)

    if frozen_checks:
        for table, expected in [("contracts",24),("obligations",48),("compliance_calendar",12)]:
            check(f"frozen_fixture_count_{table}", counts[table] == expected, counts[table], expected)
        expected_counts = {"GREEN":6,"YELLOW":10,"RED":7,"NEEDS INPUT":1}
        check("frozen_fixture_rag_counts", computed_counts == expected_counts, computed_counts, expected_counts)
        check("frozen_fixture_known_sum", values["known_sum_usd"] == 2141498, values["known_sum_usd"], 2141498)
        check("frozen_fixture_missing_value_count", values["missing_values"] == 1, values["missing_values"], 1)
        for contract_id, expected_rag in [("C003","GREEN"),("C004","YELLOW"),("C005","YELLOW"),("C006","RED"),("C023","NEEDS INPUT")]:
            actual = connection.execute("SELECT computed_rag FROM v_contract_risk WHERE contract_id = ?",(contract_id,)).fetchone()[0]
            check(f"risk_boundary_{contract_id}", actual == expected_rag, actual, expected_rag)
        null_rows = connection.execute(
            "SELECT count(*) FROM obligations WHERE contract_id='C023' AND budget_usd IS NULL "
            "AND committed_usd IS NULL AND actual_cost_usd IS NULL AND invoiced_usd IS NULL AND paid_usd IS NULL"
        ).fetchone()[0]
        check("null_money_preserved_for_C023_obligations", null_rows == 2, null_rows, 2)
        null_sum = connection.execute("SELECT sum(value_usd) FROM contracts WHERE contract_id='C023'").fetchone()[0]
        check("all_null_sum_remains_null", null_sum is None, null_sum, None)
        unknown_results = [row for row in results["q06_budget_invoice_exceptions"]["rows"] if row["contract_id"] == "C023"]
        check("null_financial_inputs_require_review", len(unknown_results) == 2 and all(
            row["financial_status"] == "NEEDS INPUT"
            and row["actual_over_budget_usd"] is None
            and row["invoiced_less_paid_usd"] is None for row in unknown_results
        ), [{k: r[k] for k in ("obligation_id","financial_status","actual_over_budget_usd","invoiced_less_paid_usd")} for r in unknown_results],
            "two C023 rows needing input with null calculations")
        for contract_id in ("C004","C009","C013","C015","C019"):
            row = dict(connection.execute("SELECT * FROM v_notice_review WHERE contract_id=?",(contract_id,)).fetchone())
            check(f"manual_notice_gate_{contract_id}", row["calculated_notice_date"] is None and row["notice_gate"].startswith("MANUAL REVIEW"),
                  {"calculated_notice_date":row["calculated_notice_date"],"notice_gate":row["notice_gate"]}, "NULL and manual review")
        deadline = connection.execute("SELECT calculated_notice_date FROM v_notice_review WHERE contract_id='C001'").fetchone()[0]
        check("calendar_notice_subtraction", deadline == "2026-11-10", deadline, "2026-11-10")
        if as_of == "2026-11-10":
            expiring = {row["contract_id"] for row in results["q01_expiring_within_90_days"]["rows"]}
            check("expiry_includes_today", "C007" in expiring, "C007" in expiring, True)
            check("expiry_includes_day_90", "C005" in expiring, "C005" in expiring, True)
            check("expiry_excludes_past_and_day_111", "C018" not in expiring and "C006" not in expiring,
                  {"past_included":"C018" in expiring,"beyond90_included":"C006" in expiring}, {"past_included":False,"beyond90_included":False})
            coi = {row["contract_id"] for row in results["q03_coi_missing_or_expired"]["rows"]}
            check("coi_missing_and_unverified_are_flagged", {"C007","C014"}.issubset(coi), sorted(coi), "includes C007 missing and C014 unverified")
            check("coi_expired_dates_are_flagged", {"C009","C023"}.issubset(coi), sorted(coi), "includes C009 and C023")
            check("coi_expiry_today_not_mislabeled_expired", "C003" not in coi, "C003" in coi, False)
            notice = {row["contract_id"]: row for row in results["q05_nonrenewal_notice_review"]["rows"]}
            draft = {k: notice["C002"][k] for k in ("contract_stage","calculated_notice_date","notice_gate","date_status")}
            check("unsigned_C002_keeps_estimate_and_asks_for_signature", draft == {
                "contract_stage":"Approval","calculated_notice_date":"2026-11-10",
                "notice_gate":"DRAFT ESTIMATE - CONFIRM SIGNATURE BEFORE RELYING ON THIS DATE",
                "date_status":"ESTIMATED DATE IS TODAY - CONFIRM SIGNATURE FIRST"}, draft, "estimate kept; signature asked for first")
            signed = {k: notice["C010"][k] for k in ("contract_stage","notice_gate","date_status")}
            check("signed_C010_keeps_delivery_prompts", signed == {
                "contract_stage":"Signed","notice_gate":"CALCULATED - VERIFY NOTICE DELIVERY",
                "date_status":"FUTURE DATE - VERIFY SOURCE AND DELIVERY"}, signed, "delivery prompts unchanged")

        # Actual transaction-scoped edge checks; roll back so delivered rows stay exact.
        connection.execute("SAVEPOINT null_gate_check")
        try:
            connection.execute("UPDATE contracts SET controlled_technology=NULL WHERE contract_id='C001'")
            missing_control = connection.execute("SELECT computed_rag FROM v_contract_risk WHERE contract_id='C001'").fetchone()[0]
            check("missing_control_answer_not_green", missing_control == "NEEDS INPUT", missing_control, "NEEDS INPUT")
            connection.execute("UPDATE contracts SET controlled_technology='Yes' WHERE contract_id='C023'")
            risk_over_unknown_value = connection.execute("SELECT computed_rag FROM v_contract_risk WHERE contract_id='C023'").fetchone()[0]
            check("red_trigger_wins_over_unknown_value", risk_over_unknown_value == "RED", risk_over_unknown_value, "RED")
        finally:
            connection.execute("ROLLBACK TO null_gate_check")
            connection.execute("RELEASE null_gate_check")

    if frozen_checks:
        # Option entries typed with stray space or another letter case are read as the option, and
        # an entry that matches no option is listed for confirmation. Each case edits one record
        # inside a savepoint, runs the report again and rolls back, so delivered rows stay exact.
        option_cases = [
            ("trailing_space_keeps_missing_coi_listed", "contracts", "C007", {"coi_required": "Yes "},
             "q03_coi_missing_or_expired", "evidence_exception", "MISSING COI", True),
            ("lower_case_keeps_missing_coi_listed", "contracts", "C007", {"coi_required": "yes"},
             "q03_coi_missing_or_expired", "evidence_exception", "MISSING COI", True),
            ("blank_coi_requirement_is_listed_not_read_as_no", "contracts", "C007", {"coi_required": None},
             "q03_coi_missing_or_expired", "evidence_exception", "CONFIRM WHETHER COI IS REQUIRED", True),
            ("full_width_space_keeps_acceptance_hold", "obligations", "OB006", {"acceptance_required": "\u3000Yes\u3000"},
             "q06_budget_invoice_exceptions", "exception_reasons", "ACCEPTANCE EVIDENCE NOT VERIFIED", True),
            ("blank_acceptance_requirement_is_listed_not_read_as_no", "obligations", "OB006", {"acceptance_required": None},
             "q06_budget_invoice_exceptions", "exception_reasons", "CONFIRM WHETHER ACCEPTANCE IS REQUIRED", True),
            ("unknown_acceptance_requirement_is_listed", "obligations", "OB006", {"acceptance_required": "In review"},
             "q06_budget_invoice_exceptions", "exception_reasons", "CONFIRM WHETHER ACCEPTANCE IS REQUIRED", True),
            ("explicit_no_clears_acceptance_hold", "obligations", "OB006", {"acceptance_required": " no "},
             "q06_budget_invoice_exceptions", "exception_reasons", "ACCEPTANCE", False),
            ("verified_evidence_clears_acceptance_hold", "obligations", "OB006", {"acceptance_evidence": "Verified\t"},
             "q06_budget_invoice_exceptions", "exception_reasons", "ACCEPTANCE", False),
        ]
        if as_of == "2026-11-10":
            option_cases += [
                ("trailing_space_keeps_overdue_payment_listed", "obligations", "OB004", {"milestone": "Payment "},
                 "q04_overdue_acceptance_payment_milestones", "status", "DUE DATE PASSED - COMPLETION UNCONFIRMED", True),
                ("unknown_milestone_is_listed_for_its_type", "obligations", "OB004", {"milestone": "Paymnt"},
                 "q04_overdue_acceptance_payment_milestones", "status", "DUE DATE PASSED - CONFIRM MILESTONE TYPE", True),
            ]
        for name, table, identifier, edits, query, column, text, present in option_cases:
            key = RECORD_KEYS[table]
            connection.execute("SAVEPOINT option_case")
            try:
                connection.execute(f"UPDATE {table} SET " + ", ".join(field + "=?" for field in edits) + f" WHERE {key}=?",
                                   (*edits.values(), identifier))
                found = [dict(row)[column] for row in connection.execute(queries[query]) if dict(row)[key] == identifier]
                actual = bool(found) and text in found[0]
                check(name, actual == present, found, f"{text!r} {'shown' if present else 'not shown'} for {identifier}")
            finally:
                connection.execute("ROLLBACK TO option_case")
                connection.execute("RELEASE option_case")

    overdue = results["q04_overdue_acceptance_payment_milestones"]["rows"]
    check("overdue_rows_use_unconfirmed_actual_completion", all(
        row["actual_date"] is None and row["planned_date"] < as_of and option(row["milestone"]) not in {"invoice","delivery"}
        for row in overdue
    ), len(overdue), "all selected rows have past due date and no completion recorded by the report date")
    # a milestone completed after the report date was still open on it
    late = {row[0] for row in connection.execute(
        "SELECT obligation_id FROM v_obligation_options WHERE milestone_option NOT IN ('invoice','delivery') AND date(planned_date) < date(?) "
        "AND actual_date IS NOT NULL AND date(actual_date) > date(?)", (as_of, as_of))}
    listed = {row["obligation_id"] for row in overdue}
    check("overdue_includes_milestones_completed_after_report_date", late <= listed, sorted(late - listed), "none missing")
    # a contract signed after the report date was not yet signed on it (round eleven of the outside audit)
    notices = results["q05_nonrenewal_notice_review"]["rows"]
    signed_later = {row[0] for row in connection.execute(
        "SELECT contract_id FROM contracts WHERE actual_signature IS NOT NULL AND date(actual_signature) > date(?)", (as_of,))}
    check("signatures_read_as_of_report_date", all(
        (row["actual_signature"] is None or row["actual_signature"] <= as_of)
        and (row["notice_basis_status"] == "SIGNED BY REPORT DATE") == (row["actual_signature"] is not None)
        and (row["contract_id"] not in signed_later or row["contract_stage"] == "Not yet signed on the report date")
        for row in notices), sorted(signed_later & {r["contract_id"] for r in notices if r["actual_signature"]}),
        "no signature after the report date counts")
    # a notice date on a contract not yet signed is an estimate: both reports ask for the signature first,
    # and only a signed contract carries the delivery prompts
    unsigned = {row[0] for row in connection.execute(
        "SELECT contract_id FROM contracts WHERE actual_signature IS NULL OR date(actual_signature) > date(?)", (as_of,))}
    draft_gate = "DRAFT ESTIMATE - CONFIRM SIGNATURE BEFORE RELYING ON THIS DATE"
    delivery = {"DATE PASSED - REVIEW RIGHTS AND DELIVERY","DUE TODAY - VERIFY DELIVERY REQUIREMENTS","FUTURE DATE - VERIFY SOURCE AND DELIVERY"}
    mixed = [row["contract_id"] for row in notices if row["calculated_notice_date"] is not None and (
        (row["notice_gate"] == draft_gate) != (row["contract_id"] in unsigned)
        or row["date_status"].endswith("CONFIRM SIGNATURE FIRST") != (row["contract_id"] in unsigned)
        or (row["contract_id"] not in unsigned
            and (row["notice_gate"] != "CALCULATED - VERIFY NOTICE DELIVERY" or row["date_status"] not in delivery)))]
    check("draft_notice_dates_ask_for_signature_first", not mixed, mixed, [])
    expiring_rows = results["q01_expiring_within_90_days"]["rows"]
    mixed = [row["contract_id"] for row in expiring_rows if not row.get("contract_stage") or (
        row["calculated_notice_date"] is not None and (row["notice_gate"] == draft_gate) != (row["contract_id"] in unsigned))]
    check("expiry_list_shows_stage_and_draft_gate", not mixed, mixed, [])
    manual_rows = [row for row in results["q05_nonrenewal_notice_review"]["rows"] if option(row["notice_basis"]) != "calendar"]
    check("noncalendar_dates_not_automatically_subtracted", all(row["calculated_notice_date"] is None for row in manual_rows),
          [{"contract_id":row["contract_id"],"date":row["calculated_notice_date"]} for row in manual_rows], "all NULL")

    # Data consistency and input-gate regressions remain executable on rebuild.
    if frozen_checks:
        renamed_count=connection.execute("SELECT count(*) FROM contracts WHERE counterparty=?",("Briar Glen Field Services Ltd.",)).fetchone()[0]
        check("sample_counterparty_count",renamed_count==4,renamed_count,4)
    blank_names=connection.execute("SELECT count(*) FROM contracts WHERE trim(counterparty)='' ").fetchone()[0]
    check("counterparty_names_complete",blank_names==0,blank_names,0)
    yellow, red = data["metadata"]["threshold_yellow_usd"], data["metadata"]["threshold_red_usd"]

    def band(value) -> str:
        return "RED" if value >= red else "YELLOW" if value >= yellow else "GREEN"

    edge_cases = [
        ("missing_amount_personal_data", {"value_usd":None,"personal_data":"Yes"},"RED"),
        ("missing_amount_controlled", {"value_usd":None,"controlled_technology":"Yes"},"RED"),
        ("missing_amount_residuals", {"value_usd":None,"risk_trigger":"Residuals"},"RED"),
        ("missing_critical", {"personal_data":None},"NEEDS INPUT"),
        ("unknown_critical", {"controlled_technology":"Unknown"},"NEEDS INPUT"),
        ("missing_entity", {"entity_verified":None},"NEEDS INPUT"),
        ("missing_authority", {"signature_authority":None},"NEEDS INPUT"),
        ("unknown_risk", {"risk_trigger":"Unclassified"},"NEEDS INPUT"),
        ("numeric_risk", {"risk_trigger":0},"NEEDS INPUT"),
        ("zero_is_valid", {"value_usd":0},band(0)),
        ("threshold_yellow", {"value_usd":yellow},band(yellow)),
        ("threshold_red_missing", {"value_usd":red,"personal_data":None},"RED"),
        ("known_no_entity", {"entity_verified":"No"},"YELLOW"),
        ("pending_review", {"reviewer_check":"Pending"},"YELLOW"),
    ]
    for name, edits, expected in edge_cases:
        connection.execute("SAVEPOINT edge_case")
        try:
            statement="UPDATE contracts SET "+", ".join(k+"=?" for k in edits)+" WHERE contract_id='C001'"
            connection.execute(statement,tuple(edits.values()))
            actual=connection.execute("SELECT computed_rag FROM v_contract_risk WHERE contract_id='C001'").fetchone()[0]
            check(name,actual==expected,actual,expected)
        finally:
            connection.execute("ROLLBACK TO edge_case")
            connection.execute("RELEASE edge_case")
    return {
        "all_passed": all(check["passed"] for check in checks),
        "source_counts": counts,
        "computed_rag_counts": computed_counts,
        "known_value_summary": values,
        "query_row_counts": {name:len(value["rows"]) for name,value in results.items()},
        "frozen_fixture_checks_enabled": frozen_checks,
        "checks": checks,
    }


def build(args, stage: Path, verification: dict) -> list[str]:
    data, source_hash, exceptions, references = load_source(args.input.expanduser().resolve())
    metadata = data["metadata"]
    as_of = args.as_of or metadata["as_of"]
    if dt.date.fromisoformat(as_of).isoformat() != as_of:
        raise ValueError("--as-of must be YYYY-MM-DD")
    connection = sqlite3.connect(stage / "contracts_demo.sqlite")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        connection.executescript((HERE/"schema.sql").read_text(encoding="utf-8"))
        connection.execute(
            "INSERT INTO dataset_settings VALUES (1,?,?,?,?,?,?,?,?,?,?)",
            (as_of, metadata["currency"], 1, metadata["policy_id"], metadata["threshold_yellow_usd"],
             metadata["threshold_red_usd"], metadata["near_term_days"], source_hash, metadata["notes"],
             json.dumps(metadata,sort_keys=True,ensure_ascii=False)),
        )
        contracts = [dict(row, notice_days=None) if row["contract_id"] in exceptions else row
                     for row in data["contracts"]]
        insert_rows(connection,"contracts",CONTRACT_COLUMNS,contracts)
        connection.executemany("INSERT INTO notice_day_exceptions VALUES (?,?)", exceptions.items())
        insert_rows(connection,"obligations",OBLIGATION_COLUMNS,data["obligations"])
        insert_rows(connection,"compliance_calendar",CALENDAR_COLUMNS,data["compliance_calendar"])
        connection.commit()
        queries = named_queries(HERE/"queries.sql")
        results = run_queries(connection,stage,queries)
        verification.update(verify(connection, data, results, not args.accept_custom_dataset, as_of, references, dict(queries)))
        verification.update({
            "as_of_date":as_of,"source_sha256":source_hash,"sqlite_version":sqlite3.sqlite_version,
            "executed_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "null_csv_sentinel":NULL_CSV,
        })
        if exceptions:
            verification["notice_days_for_review"] = sorted(exceptions)
        unknown, cleaned = review_options(data)
        if unknown:
            verification["options_for_review"] = unknown
        if cleaned:
            verification["options_read_after_cleanup"] = cleaned
        if not verification["all_passed"]:
            failures = [item["name"] for item in verification["checks"] if not item["passed"]]
            problems = ["Failed checks: " + ", ".join(failures)]
            for row in results["q05_nonrenewal_notice_review"]["rows"]:
                gate = row["notice_gate"]
                if "NOTICE DAYS" in gate or "NOTICE METHOD" in gate:
                    field = "notice_days" if "NOTICE DAYS" in gate else "notice_method"
                    problems.append(f"{row['contract_id']}.{field}: {gate}")
            raise ValueError("\n".join(problems))
        copies = write_share_copies(stage,results,as_of) if args.share_copies else []
        connection.commit()
        return copies
    finally:
        connection.close()


def publish(files: list[tuple[Path, Path]]) -> None:
    """Prepare all backups before replacing anything. Roll back a failed rename."""
    backups = {}
    for staged, target in files:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise OSError(f"Expected a regular output file at {target}")
        if target.exists():
            backup = staged.with_name(staged.name + ".previous")
            shutil.copy2(target, backup)
            backups[target] = backup
    changed = []
    try:
        for staged, target in files:
            staged.replace(target)
            changed.append(target)
    except BaseException:
        for target in reversed(changed):
            if target in backups:
                backups[target].replace(target)
            else:
                target.unlink(missing_ok=True)
        raise


def run_batch(args, output: Path, audit: Path | None, verification: dict) -> list[str]:
    """Stage each file on its destination filesystem, including the success audit."""
    output.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        stage = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=output, prefix=".build-")))
        copies = build(args, stage, verification)
        as_of = verification["as_of_date"]
        dated = {name: sorted(path.name for path in output.glob(f"{name}_as_of_*.csv") if path.is_file())
                 for name in verification["query_row_counts"]}
        if not args.share_copies:
            # A share copy written earlier for this report date would stay behind unchanged and could be
            # forwarded as if it belonged to this run. Stop before anything is replaced.
            earlier = sorted(name for query, names in dated.items() for name in names if name == f"{query}_as_of_{as_of}.csv")
            if earlier:
                raise ValueError(
                    f"This folder already holds share copies dated {as_of} from an earlier run: " + ", ".join(earlier)
                    + ". This run would leave them unchanged beside new reports. Add --share-copies to replace them,"
                    " or choose a new, empty --output-dir. Nothing was changed.")
        names = ["contracts_demo.sqlite"] + [f"{name}.csv" for name in verification["query_row_counts"]] + copies
        verification["files_written"] = names
        other_dates = sorted(name for query, found in dated.items() for name in found if name not in copies)
        if other_dates:
            verification["dated_copies_left_unchanged"] = other_dates
        files = [(stage / name, output / name) for name in names]
        if audit:
            audit.mkdir(parents=True, exist_ok=True)
            location = stage if audit == output else Path(stack.enter_context(
                tempfile.TemporaryDirectory(dir=audit, prefix=".audit-")))
            record = location / "verification_results.json"
            record.write_text(json.dumps(verification, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            files.append((record, audit / record.name))
        # Concurrent writers to one directory must not interleave their batches.
        for folder in sorted({output, audit} if audit else {output}):
            lock = folder / ".contracts-publishing"
            lock.mkdir()
            stack.callback(lock.rmdir)
        publish(files)
        return copies


def log_failure(audit: Path | None, verification: dict, error: Exception) -> None:
    failure = dict(verification, all_passed=False, published=False, error=str(error))
    print(f"Build failed. Do not share reports from this run. {error}", file=sys.stderr)
    if audit:
        try:
            audit.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", dir=audit, encoding="utf-8", delete=False,
                                             prefix="verification_failed_", suffix=".json") as log:
                json.dump(failure, log, indent=2, ensure_ascii=False)
                log.write("\n")
            print(f"Error log: {log.name}", file=sys.stderr)
        except OSError as exc:
            print(f"Could not save error log: {exc}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=HERE.parent/"synthetic_data.json")
    parser.add_argument("--output-dir",type=Path,default=HERE)
    parser.add_argument("--as-of",default=None,help="ISO reporting date; defaults to source metadata")
    parser.add_argument("--audit-dir",type=Path,default=None,help="Optional directory for verification details")
    parser.add_argument("--accept-custom-dataset",action="store_true",help="Do not enforce frozen fixture counts and boundary records")
    parser.add_argument("--share-copies",action="store_true",
        help="Also write <query>_as_of_<date>.csv copies with an as_of_date column for forwarding; standard CSVs are unchanged")
    args = parser.parse_args()
    output = args.output_dir.expanduser().resolve()
    audit = args.audit_dir.expanduser().resolve() if args.audit_dir else None
    verification = {}
    try:
        share_copies = run_batch(args, output, audit, verification)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, sqlite3.Error, csv.Error) as exc:
        log_failure(audit, verification, exc)
        return 1
    db = output / "contracts_demo.sqlite"
    as_of = verification["as_of_date"]
    print(json.dumps({"database":str(db),"counts":verification["source_counts"],
        "rag":verification["computed_rag_counts"],"known_value":verification["known_value_summary"],
        "query_rows":verification["query_row_counts"],"checks_passed":len(verification["checks"]),
        **({key: verification[key] for key in ("notice_days_for_review", "options_for_review",
                                              "options_read_after_cleanup") if key in verification}),
        **({"as_of_date":as_of,"share_copies":share_copies} if share_copies else {}),
        "files_written":verification["files_written"],
        **({"dated_copies_left_unchanged":verification["dated_copies_left_unchanged"]}
           if "dated_copies_left_unchanged" in verification else {})},indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
