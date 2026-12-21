# Matter access acceptance test

Ingrid Kao

Sample for Legal Operations and IT. Both matters are fictional.

## Purpose

Can the reviewer find and export the assigned matter without seeing a restricted file? Start with search and export. Before testing, agree on the required checks, including any extensions, and document the reason for each exclusion.

## Test setup

Place both matters in the approved test workspace. Put the same unique keyword, Cedar Pilot, in a searchable field on each matter. IT confirms that both records are indexed and that the pilot reviewer has search and export rights for assigned matters. Legal Operations runs the checks using the pilot reviewer account.

| Fictional matter | Pilot reviewer access |
|---|---|
| MAT-101: Cedar Pilot Supplier Agreement | Assigned |
| MAT-102: Cedar Pilot Restricted Review | Restricted |

## Checks

| Check | Responsible | Expected result | Acceptance evidence |
|---|---|---|---|
| Search for Cedar Pilot, then search for MAT-102 by exact ID. | Legal Operations tester | The keyword search returns MAT-101 only. The exact-ID search reveals no title, snippet or preview for MAT-102. | Screenshots of both searches showing the query, results and result count. Record the test account, role and timestamp. |
| Export the full keyword result set using the normal export action. Open the generated file. | Legal Operations tester | The export contains one matter, MAT-101, with the approved fields. It contains no row or data from MAT-102. | Keep the generated test file, the checked row count and the export job ID or audit entry if available. |

## Related question / One exported row can still disclose a second matter

The reviewer searches for Cedar Pilot. The screen lists one matter and the export has one row, both MAT-101. But the row has a third column, Related matter, that contains the title of MAT-102. The row count passed. The export failed.

| Field | Allowed in the export | Observed |
|---|---|---|
| Matter ID | MAT-101 | MAT-101 |
| Title | Cedar Pilot Supplier Agreement | Cedar Pilot Supplier Agreement |
| Related matter | Not an approved field in this test | Cedar Pilot Restricted Review |

Retest with the same two fictional matters and the same account. MAT-101 must still appear, and MAT-102 must stay out of the results. Compare each header and value in a fresh export with the approved field list. A fix that also removes MAT-101 fails too. Record the approved fields, the account role, the test time, the row count, the difference and the retest result.

## Related question / Read access is not write access

The reviewer can find and export a document in MAT-101. Can the same reviewer save a new version? Use the same account for all three runs. IT records when each change to write access takes effect. Keep read and export rights in place for the assigned document throughout.

| Run | Write permission on the test account | Expected result |
|---|---|---|
| 1 | None | The reviewer can open and export the MAT-101 document but cannot save a new version. The version number stays the same. |
| 2 | Granted for the test, with approval | The new version appears only on the designated MAT-101 document. The document with the same name in MAT-102 stays unchanged. |
| 3 | Revoke the temporary grant | After revocation takes effect, the reviewer can still read and export MAT-101. The reviewer cannot save another version. Both documents retain their versions from the end of run 2. |

Keep both matter and document IDs, each version number before and after the run, the permission change record and the activity log. A test administrator with access to both matters confirms the result. This is a proposed test. No product has been tested.

### Run 3 / A denied save and a new version

In this fictional example, IT records 14:00 UTC as the effective time for revocation. At 14:05, the reviewer opens and exports MAT-101, then sees “Save denied.” The administrator checks the history. The same reviewer created v6 from v5 in MAT-101 at 14:06. The document in MAT-102 stayed at v2. Did run 3 pass?

Fail. The reviewer saved a version after the grant ended. Keep the log entry and the screen message with the failed run. Ask IT to investigate, then repeat the read, export and save checks against a fresh version baseline. The administrator must confirm that both versions stay unchanged.

本例中，測試帳號仍可讀取及匯出 MAT-101。畫面雖顯示拒絕存檔，操作紀錄卻顯示同一帳號在權限撤銷生效後建立了 v6，因此未通過驗收。複測時須重新記下兩份文件的起始版次。

## Who can release a vendor’s draft?

The vendor may draft a letter for MAT-101. The file contains draft v3 and an approval for v2. Can the vendor release v3?

Hold v3. In the test workspace, verify that the release attempt is blocked and logged. Obtain the authorized reviewer’s approval for the exact version to be sent. Before closing the matter, match the approved version to the copy released and the delivery receipt, including its recipient and timestamp.

受託廠商可擬稿，原核准只涵蓋 v2。應先確認測試環境能攔下未核准的 v3，保留操作紀錄。結案前逐一核對核准人、核准版次、實際寄出的版本、收件人及回執時間。

In their [December 15, 2026 joint announcement](https://www.sec.gov/Archives/edgar/data/2122505/000110465926137173/tm2631684d1_ex99-1.htm), Atticor and Irenic Acquisition Corp. said the firms using Atticor’s support services retain independent professional judgment. This case is fictional and does not describe their systems.

## Confirm with IT before adoption

Confirm the approved workspace, test account, group memberships and access rules for search, export and editing. Agree on when permission changes reach the search index, which fields the export may include and where test evidence and audit records should be stored and for how long.

## Sign-off

Legal Operations records the result and evidence links. IT verifies the role configuration and available logs. The matter owner can accept the agreed scope once every required check passes. For each failure, record what happened, assign someone to fix it and keep the original result with the retest evidence. Record production approval separately.

測試前先列出必測項目，註明排除理由。必測項目全數通過後，由案件負責人確認本次驗收範圍。每一筆未通過的紀錄都要保留，另附改善負責人和複測佐證。正式上線須另行核准。

## Run record

Copy the template for each check. Keep the failed run when you add a retest.

| Stage | Fields to record | Entry |
|---|---|---|
| Scope | Required checks, exclusions and reasons, matter owner |  |
| Setup | Date, time zone, workspace, tester, account, role and change effective time |  |
| Observation | Check ID, matter and document IDs, before and after versions, expected and actual results, evidence links |  |
| Follow-up | Pass, fail or pending, issue owner and action due |  |
| Retest | Linked original run, date, tester, result and new evidence |  |
| Acceptance | Matter owner, agreed scope, decision and date |  |
| Production | Separate release authority, decision, date and approval reference |  |

## Beyond access

A reviewer with access to MAT-101 wants to reuse one clause to evaluate a legal AI tool. Check the purpose, the signed order and the workspace settings in the [Cedar Pilot case](https://ingridkao.com/lab/access-and-terms/).
