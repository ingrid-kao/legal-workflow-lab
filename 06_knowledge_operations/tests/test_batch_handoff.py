"""A batch passed from one person to another: missing cases, copies, statuses and dated results."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_check_knowledge import Workspace, case
import check_knowledge as ck

AFTER_REVIEW_DATE = date(2027, 3, 16)


def by_file(result, name):
    return next(e for e in result["escalations"] if e["file"] == name)


class Batch(unittest.TestCase):
    def setUp(self):
        self.w = Workspace().__enter__()
        self.addCleanup(self.w.__exit__)
        self.cases = self.w.root / "escalations"

    def batch(self, as_of=ck.AS_OF):
        return self.w.run(as_of)["summary"]["batch"]

    def test_the_fixed_batch_is_complete(self):
        self.assertEqual(self.batch(), {"expected": 3, "received": 3, "complete": True, "missing": [],
                                        "coverage": "every expected case was received", "findings": []})

    def test_missing_case_is_named(self):
        (self.cases / "ESC-101.json").unlink()
        summary = self.w.run()["summary"]
        self.assertEqual((summary["escalations_passing"], summary["escalations_checked"]), (2, 2))
        self.assertIs(summary["batch"]["complete"], False)
        self.assertEqual(summary["batch"]["findings"], ["missing case ESC-101, expected in ESC-101.json"])
        # Every line passes on its own terms and still says that the batch is short.
        result = self.w.run()
        status = {"expected": 3, "received": 2, "complete": False, "missing": ["ESC-101"],
                  "coverage": "the files received do not match the expected list"}
        self.assertEqual([(e["ok"], e["batch"]) for e in result["escalations"]], [(True, status)] * 2)
        self.assertEqual([a["batch"] for a in result["articles"]], [status] * 3)

    def test_a_copy_cannot_stand_in_for_a_missing_case(self):
        self.assertEqual(self.w.run(AFTER_REVIEW_DATE)["summary"]["escalations_passing"], 2)
        shutil.copyfile(self.cases / "ESC-102.json", self.cases / "ESC-101.json")
        result = self.w.run(AFTER_REVIEW_DATE)
        self.assertEqual(result["summary"]["escalations_passing"], 1)
        self.assertEqual(result["summary"]["batch"]["missing"], ["ESC-101"])
        self.assertEqual(by_file(result, "ESC-101.json")["problems"],
                         ["case number ESC-102 is also in ESC-102.json",
                          "file holds case ESC-102, the expected list has ESC-101"])
        self.assertEqual(by_file(result, "ESC-102.json")["problems"], ["case number ESC-102 is also in ESC-101.json"])

    def test_an_extra_copy_is_reported_and_neither_file_is_chosen(self):
        for name in ("ESC-101 (1).json", "Copy of ESC-101.JSON"):
            with self.subTest(name=name):
                shutil.copyfile(self.cases / "ESC-101.json", self.cases / name)
                result = self.w.run()
                self.assertIn("file is not on the expected list", by_file(result, name)["problems"])
                self.assertFalse(by_file(result, name)["ok"] or by_file(result, "ESC-101.json")["ok"])
                self.assertTrue((self.cases / name).is_file())
                (self.cases / name).unlink()

    def test_two_cases_under_one_number(self):
        for number in ("ESC-101", " ESC-101 ", "esc-101", "ESC-101\u200b", "ESC\u2011101", "\uff25SC-101"):
            with self.subTest(number=number):
                self.w.edit_json("escalations/ESC-102.json", lambda r: r.update(id=number))
                result = self.w.run()
                self.assertEqual(result["summary"]["batch"]["missing"], ["ESC-102"])
                self.assertIn("case number ESC-101 is also in ESC-102.json", by_file(result, "ESC-101.json")["problems"])
                self.assertEqual(by_file(result, "ESC-102.json")["id"], number)

    def test_a_case_number_that_needs_retyping_is_shown_as_recorded(self):
        self.w.edit_json("escalations/ESC-102.json", lambda r: r.update(id="ESC-102 "))
        self.assertEqual(by_file(self.w.run(), "ESC-102.json")["problems"][0],
                         'case number holds a space or an unusual character: "ESC-102 "')
        self.w.edit_json("escalations/ESC-102.json", lambda r: r.update(id="esc-102"))
        self.assertEqual(by_file(self.w.run(), "ESC-102.json")["problems"],
                         ['case number is written "esc-102", the expected list has ESC-102'])

    def test_blank_or_absent_case_number(self):
        for change, recorded in ((lambda r: r.update(id="   "), '"   "'), (lambda r: r.pop("id"), "null")):
            with self.subTest(recorded=recorded):
                self.w.edit_json("escalations/ESC-101.json", change)
                result = self.w.run()
                self.assertEqual(by_file(result, "ESC-101.json")["problems"],
                                 [f"case number is blank, recorded as {recorded}"])
                self.assertEqual(result["summary"]["batch"]["missing"], ["ESC-101"])

    def test_exchanged_file_names(self):
        a, b, c = self.cases / "ESC-101.json", self.cases / "ESC-102.json", self.cases / "held"
        a.rename(c), b.rename(a), c.rename(b)
        result = self.w.run()
        self.assertEqual(result["summary"]["escalations_passing"], 1)
        self.assertEqual(by_file(result, "ESC-101.json")["problems"], ["file holds case ESC-102, the expected list has ESC-101"])

    def test_an_empty_folder_is_not_a_complete_batch(self):
        for path in self.cases.glob("*.json"):
            path.unlink()
        batch = self.batch()
        self.assertEqual((batch["received"], batch["complete"], batch["missing"]), (0, False, ["ESC-101", "ESC-102", "ESC-103"]))
        self.assertIn("no case files received", batch["findings"])
        # An empty list of cases says nothing. The single file still names the batch and what is missing.
        handoff = self.w.run()["handoff"]
        self.assertEqual((handoff["escalations"], handoff["batch_id"], handoff["batch"]["expected"], handoff["batch"]["missing"],
                          handoff["batch"]["coverage"], handoff["action_authorized"]),
                         ([], "DEMO-ESC-2026-11", 3, ["ESC-101", "ESC-102", "ESC-103"], "no case files received", False))

    def test_a_file_that_cannot_be_read_is_reported(self):
        for text in ('{"id": "ESC-101",', "[]"):
            with self.subTest(text=text):
                (self.cases / "ESC-101.json").write_text(text, encoding="utf-8")
                result = self.w.run()
                self.assertFalse(by_file(result, "ESC-101.json")["ok"])
                self.assertEqual(result["summary"]["batch"]["missing"], ["ESC-101"])

    def test_a_field_written_twice_is_reported(self):
        path = self.cases / "ESC-101.json"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace('"status": "requested",', '"status": "confirmed", "status": "requested",'), encoding="utf-8")
        self.assertEqual(by_file(self.w.run(), "ESC-101.json")["problems"], ["field written twice: status"])

    def test_another_source_with_a_matching_hash_is_reported(self):
        other = json.loads((self.cases / "ESC-103.json").read_text(encoding="utf-8"))["source"]
        self.w.edit_json("escalations/ESC-102.json", lambda r: r.update(source=other))
        self.assertIn("source differs from the expected list", by_file(self.w.run(), "ESC-102.json")["problems"])

    def test_without_a_list_the_results_cover_the_files_received(self):
        (self.w.root / ck.EXPECTED_LIST).unlink()
        (self.cases / "ESC-101.json").unlink()
        batch = self.batch()
        self.assertEqual((batch["expected"], batch["complete"], batch["findings"]), (None, None, []))
        self.assertIn("a missing case cannot be detected", batch["coverage"])
        self.assertEqual({e["batch"]["coverage"] for e in self.w.run()["escalations"]}, {batch["coverage"]})
        shutil.copyfile(self.cases / "ESC-102.json", self.cases / "ESC-102 (1).json")
        self.assertIs(self.batch()["complete"], False)
        for path in self.cases.glob("*.json"):
            path.unlink()
        self.assertEqual((self.batch()["complete"], self.batch()["findings"]), (False, ["no case files received"]))

    def test_a_list_for_other_cases(self):
        fixed = self.w.run()["summary"]["run_id"]
        self.assertEqual(self.w.run()["summary"]["run_id"], fixed)
        self.assertNotEqual(self.w.run(AFTER_REVIEW_DATE)["summary"]["run_id"], fixed)
        self.w.edit_json(ck.EXPECTED_LIST, lambda d: d.update(batch_id="OTHER-1", cases=d["cases"][1:]))
        (self.cases / "ESC-101.json").unlink()
        summary = self.w.run()["summary"]
        self.assertEqual((summary["batch_id"], summary["batch"]["complete"]), ("OTHER-1", True))
        self.assertNotEqual(summary["run_id"], fixed)

    def test_an_unusable_list_is_an_error(self):
        first = lambda d: d["cases"][0]
        for change in (lambda d: d.update(cases=[]), lambda d: d.pop("cases"), lambda d: d["cases"].append(first(d)),
                       lambda d: first(d).update(id=" "), lambda d: first(d).update(id="esc-102")):
            self.w.edit_json(ck.EXPECTED_LIST, change)
            with self.assertRaises(ValueError):
                self.w.run()
            shutil.copy(ROOT / ck.EXPECTED_LIST, self.w.root / ck.EXPECTED_LIST)


class PreservationAndFields(unittest.TestCase):
    def problems(self, change, name="ESC-101"):
        with Workspace() as w:
            w.edit_json(f"escalations/{name}.json", change)
            return case(w.run(), name)["problems"]

    def preservation(self, **fields):
        return self.problems(lambda r: r["preservation"].update(fields))

    def test_a_status_is_taken_as_written(self):
        for status in ("Confirmed", "confirmed ", "completed", "", None, True, ["confirmed"]):
            with self.subTest(status=status):
                self.assertTrue(any("preservation status must be requested or confirmed" in x
                                    for x in self.preservation(status=status, system_owner_confirmation=True)))
        self.assertTrue(self.problems(lambda r: r["preservation"].pop("status")))

    def test_another_spelling_does_not_replace_the_acknowledgment(self):
        for status in ("confirmed", "Confirmed", "confirmed "):
            with self.subTest(status=status):
                self.assertIn("preservation completion lacks system-owner confirmation", self.preservation(status=status))

    def test_a_confirmed_pause_needs_the_value_true(self):
        for value in (False, None, "true", 1):
            with self.subTest(value=value):
                self.assertIn("preservation completion lacks system-owner confirmation",
                              self.preservation(status="confirmed", system_owner_confirmation=value))
        self.assertEqual(self.preservation(status="confirmed", system_owner_confirmation=True), [])

    def test_the_acknowledgment_is_recorded_even_when_it_is_open(self):
        self.assertEqual(self.problems(lambda r: r["preservation"].pop("system_owner_confirmation")),
                         ["system_owner_confirmation must be true or false, recorded as null"])
        self.assertEqual(self.preservation(system_owner_confirmation=True),
                         ["the system owner has confirmed but the status is still requested"])

    def test_only_the_case_on_that_path_needs_a_preservation_record(self):
        self.assertEqual([e["ok"] for e in ck.run()["escalations"]], [True, True, True])
        for change in (lambda r: r.pop("preservation"), lambda r: r.update(preservation={})):
            self.assertEqual(self.problems(change), ["missing preservation record"])

    def test_spaces_do_not_fill_a_field(self):
        for field, value, problem in (("next_action", "  ", "missing next_action"), ("decision", "\t", "missing decision"),
                                      ("named_reviewer", "\n", "missing named_reviewer"),
                                      ("unknowns", [" "], "unknowns has a blank or unusable entry"),
                                      ("quotes", ["I have not attached an authorization document.", ""],
                                       "quotes has a blank or unusable entry")):
            with self.subTest(field=field):
                self.assertIn(problem, self.problems(lambda r: r.update({field: value})))

    def test_values_of_the_wrong_kind_are_reported(self):
        kinds = {field: (7, True, ["x"], {"x": 1}) for field in ("id",) + ck.TEXT_FIELDS}
        kinds.update({field: (7, "x", [7], {"x": 1}) for field in ck.LIST_FIELDS + ("guidance_used",)})
        kinds.update({field: (7, "x", ["x"], {"x": 1}) for field in ("source", "authority_granted", "preservation")})
        for field, values in kinds.items():
            for value in values:
                with self.subTest(field=field, value=value), Workspace() as w:
                    w.edit_json("escalations/ESC-101.json", lambda r: r.update({field: value}))
                    row = by_file(w.run(), "ESC-101.json")
                    self.assertFalse(row["ok"] or row["action_authorized"])


class DatedResults(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name) / "copy"
        shutil.copytree(ROOT, self.folder, ignore=shutil.ignore_patterns("__pycache__", "*.html"))
        self.saved = self.read(self.folder / "results")

    def read(self, folder):
        return {p.name: p.read_bytes() for p in folder.iterdir()}

    def written(self):
        """When each saved result was last written. The same content written again also counts."""
        return {p.name: p.stat().st_mtime_ns for p in (self.folder / "results").iterdir()}

    def command(self, *args):
        done = subprocess.run([sys.executable, "-B", str(self.folder / "check_knowledge.py"), *args], cwd=self._tmp.name,
                              capture_output=True, text=True, encoding="utf-8")
        return done.returncode, done.stdout, done.stderr

    def test_the_screen_names_the_date_the_batch_the_case_and_the_reason(self):
        code, screen, _ = self.command("--as-of", "2027-03-15")
        self.assertEqual((code, "escalations: 3 of 3 pass" in screen), (0, True))
        code, screen, _ = self.command("--as-of", "2027-03-16")
        self.assertEqual(code, 1)
        for text in ("as of 2027-03-16", "batch DEMO-ESC-2026-11: 3 expected, 3 received, complete", "2 of 3 pass",
                     "ESC-101.json (ESC-101): relies on KA-01, which is not eligible for legal_intake"):
            self.assertIn(text, screen)
        # A date in the command never writes over saved results, not even the date they were made for.
        written = self.written()
        (self.folder / "escalations" / "ESC-103.json").unlink()
        for day in ("2026-11-10", "2026-11-11", "2027-03-16"):
            code, screen, _ = self.command("--as-of", day)
            self.assertEqual((code, "missing case ESC-103" in screen, "nothing saved" in screen), (1, True, True))
        self.assertEqual((self.read(self.folder / "results"), self.written()), (self.saved, written))

    def test_results_for_another_date_go_to_their_own_folder(self):
        code, screen, _ = self.command("--as-of", "2027-03-16", "--out", "handoff")
        out = Path(self._tmp.name) / "handoff"
        self.assertEqual((code, "saved in handoff" in screen), (1, True))
        summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
        rows = json.loads((out / "escalation_checks.json").read_text(encoding="utf-8"))
        self.assertEqual((summary["as_of"], summary["batch_id"]), ("2027-03-16", "DEMO-ESC-2026-11"))
        self.assertEqual([(e["file"], e["id"]) for e in summary["escalations_failing"]], [("ESC-101.json", "ESC-101")])
        self.assertIn("KA-01", summary["escalations_failing"][0]["problems"][0])
        self.assertEqual({(r["as_of"], r["batch_id"]) for r in rows}, {("2027-03-16", "DEMO-ESC-2026-11")})
        articles = json.loads((out / "article_checks.json").read_text(encoding="utf-8"))
        self.assertEqual({(r["as_of"], r["batch_id"], r["run_id"]) for r in articles + rows},
                         {("2027-03-16", "DEMO-ESC-2026-11", summary["run_id"])})
        # One file for one recipient: the same run, the batch, every line and no authority to act.
        handoff = json.loads((out / "handoff.json").read_text(encoding="utf-8"))
        self.assertEqual((handoff["format"], handoff["run_id"], handoff["batch"]), (ck.HANDOFF_FORMAT, summary["run_id"], summary["batch"]))
        self.assertEqual([[r["id"] for r in handoff[k]] for k in ("articles", "escalations")], [[r["id"] for r in x] for x in (articles, rows)])
        self.assertEqual({handoff["action_authorized"]} | {r["action_authorized"] for r in handoff["escalations"] + rows}, {False})
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["article_checks.json", "escalation_checks.json", "handoff.json", "summary.json"])
        self.assertEqual(self.read(self.folder / "results"), self.saved)

    def test_saved_results_are_never_written_over(self):
        for target in (self.folder / "results", self.folder / "README.md"):
            code, screen, error = self.command("--as-of", "2027-03-16", "--out", str(target))
            self.assertEqual((code, screen), (2, ""))
            self.assertIn("--out needs a new or empty folder", error)
        self.assertEqual(self.read(self.folder / "results"), self.saved)

    def test_the_exit_code_follows_the_batch(self):
        self.assertEqual(self.command("--out", "a")[0], 0)
        code, screen, _ = self.command()
        self.assertEqual((code, "results/ rebuilt: the files there were written over" in screen), (0, True))
        (self.folder / "escalations" / "ESC-103.json").unlink()
        code, screen, _ = self.command("--out", "b")
        self.assertEqual(code, 1)
        self.assertIn("3 expected, 2 received, does not match the list\n  missing case ESC-103, expected in ESC-103.json", screen)
        (self.folder / ck.EXPECTED_LIST).unlink()
        code, screen, _ = self.command("--out", "c")
        self.assertEqual(code, 0)
        self.assertIn("batch: no expected list, 2 received; missing cases are not detected", screen)
        (self.folder / ck.EXPECTED_LIST).write_text("{}", encoding="utf-8")
        self.assertEqual(self.command("--out", "d")[0], 2)

    def test_an_unusable_command_stops_before_any_check(self):
        for args in (("--as-of",), ("--as-of", "2027-02-30"), ("--out",), ("--as-of", "2027-03-16", "--as-of", "2027-03-17"), ("x",)):
            with self.subTest(args=args):
                self.assertEqual(self.command(*args)[:2], (2, ""))


if __name__ == "__main__":
    unittest.main()
