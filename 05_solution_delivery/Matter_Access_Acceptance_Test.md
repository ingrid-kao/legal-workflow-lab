# Matter access acceptance test

Ingrid Kao

One-page sample for Legal Operations and IT. Both matters are fictional.

## Purpose

Verify that a pilot reviewer can find and export an assigned matter while a restricted matter stays out of both results.

## Test setup

Place both matters in the approved test workspace. Put the same unique keyword, Cedar Pilot, in a searchable field on each matter. IT confirms that both records are indexed and that the pilot reviewer has search and export rights for assigned matters. Legal Operations runs the checks using the pilot reviewer account.

| Fictional matter | Pilot reviewer access |
|---|---|
| MAT-101: Cedar Pilot Supplier Agreement | Assigned |
| MAT-102: Cedar Pilot Restricted Review | Restricted |

## Checks

| Check | Responsible | Expected result | Acceptance evidence |
|---|---|---|---|
| Search for Cedar Pilot, then search for MAT-102 by exact ID. | Legal Operations tester | The keyword search returns MAT-101 only. The exact-ID search reveals no title, snippet, or preview for MAT-102. | Screenshots of both searches showing the query, results, and result count. Record the test account, role, and timestamp. |
| Export the full keyword result set using the normal export action. Open the generated file. | Legal Operations tester | The export contains one matter, MAT-101, with the approved fields. It contains no row or data from MAT-102. | Keep the generated test file, the checked row count, and the export job ID or audit entry if available. |

## Confirm with IT before adoption

Confirm the approved workspace, test account and group memberships, and the access rules that should apply to search and export. Agree on when permission changes reach the search index, which fields the export may include, and where test evidence and audit records should be stored and for how long.

## Sign-off

Legal Operations records the result and evidence links. IT verifies the role configuration and available logs. The matter data owner accepts the test when both checks pass. If either check fails, record the observed result, assign a remediation owner, and retest before sign-off.

## Run record

| Date | Workspace | Tester | Result | Approver |
|---|---|---|---|---|
| &nbsp; | &nbsp; | &nbsp; | &nbsp; | &nbsp; |
