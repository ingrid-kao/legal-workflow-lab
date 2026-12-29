# Knowledge operations: a handoff someone can act on

**Ingrid Kao | Synthetic demonstration | November 10, 2026**

This example turns an intake message into a short decision record: source facts, interpretation, unknowns, immediate next action and a named decision owner. A separate gate checks whether guidance is current and approved before it can be displayed to a permitted role.

Start with [the management handoff](Management_Handoff.md), then inspect [ESC-101](escalations/ESC-101.json) and [the executed results](results/summary.json).

## The decision that matters

The outside sender requests both preservation and an account export. Those requests take different paths under the fictional policy.

| Item | Recorded position |
|---|---|
| Source facts | The sender requests retention and an export; the sender states that no authorization document is attached. |
| Immediate preservation step | Ask the system owner to pause routine deletion for the named account pending Counsel review. Track acknowledgment; do not record the pause as completed without it. |
| Disclosure boundary | No disclosure or export until identity and authority are verified through an approved channel and Counsel approves the scope. |
| Decision owner | Fictional Counsel; Legal Intake owns the evidence packet and follow-up. |

ESC-102 compares a requester's proposed termination/refund conclusion with the supplied clause. ESC-103 routes a changed residuals clause out of the unchanged-template NDA process. Each record keeps exact source quotations next to its factual summary. Interpretations and open questions are separate fields.

## Guidance checked before use

| Article | Fixed result as of November 10, 2026 |
|---|---|
| KA-01: Records retention or export request | Eligible for its permitted roles |
| KA-02: Self-service NDA checklist | Blocked: draft, without approval or review dates |
| KA-03: Notice date calculation | Blocked: review overdue |

The gate checks article and source hashes, version, source sections, approval to that text and source snapshot, a separate approver, review dates, local file boundaries and the requested role. Escalations must use eligible guidance, retain exact source quotes, map every fact to a quote, name a separate reviewer and grant no disclosure, export or signing authority.

The quote check establishes that the cited words exist; a person still decides whether the summary and legal interpretation are correct. Roles and approval records are fixture inputs, not authenticated identities. All requests, policies, people and approvals are fictional. The program executes no preservation, disclosure, export or signing action.

## Whether the batch is complete

[expected_cases.json](expected_cases.json) lists the three cases this batch should hold: file, case number, source message and whether the case needs a preservation record. It is written apart from the case files and kept outside their folder. The files received are compared with it before any result counts.

| What arrives | What the check reports |
|---|---|
| Two of three files | The missing case and the file it was expected in. The files received can still pass one by one |
| One case copied into another case's file | The missing case, both files that share a case number and the file that holds the wrong case |
| An extra copy such as `ESC-101 (1).json` | The copy and the original. Neither is chosen and nothing is deleted |
| A blank case number, or one with a space or an unusual character | The value as recorded |
| An empty folder | No case files received |

For your own cases, write your own list. Without one, the results cover the files received and the screen says that missing cases are not detected.

## A request and its acknowledgment

A preservation step has two status values. `requested` means that the system owner has yet to answer. `confirmed` also needs `system_owner_confirmation: true`. Any other spelling, an empty status or a missing confirmation field sends the record back. ESC-102 and ESC-103 carry no preservation request and need no such record. The program reads these two fields only. A person compares them with the wording of the decision and with the owner's actual reply.

## Reproduce

Python 3.10 or later; standard library only. From this folder:

```sh
python3 check_knowledge.py
python3 check_knowledge.py --as-of 2027-03-16 --out handoff_2027-03-16
python3 -m unittest discover -s tests -v
```

The commands work from another working directory when their script and folder paths are supplied. The default run rewrites `results/` with the fixed date. `--as-of YYYY-MM-DD` alone prints a different-date evaluation and saves nothing. With `--out` the same three result files go to a new folder, each with its evaluation date and batch, so the saved results of November 10, 2026 are not sent along by mistake. The screen names every failing case with its reasons. The exit code is 0 only when every case passes and nothing is missing from the batch.

**Executed result:** 56 behavioral tests pass, with zero failures or errors. The fixed run selects one of three articles and validates all three escalation packets. Every packet retains named review; no result grants execution authority. Tests include changed evidence, unauthorized roles, stale and future review dates, an impossible or future received date, changed approval/source snapshots, path and symlink escape, unsupported facts, missing permission fields and a claimed preservation completion without acknowledgment. They also cover missing, copied, renamed and unreadable case files, blank fields, statuses in another spelling and results for another date.

Inspect [demo facts](results/demo_facts.json), [article checks](results/article_checks.json), [escalation checks](results/escalation_checks.json) and [test results](results/test_results.json).
