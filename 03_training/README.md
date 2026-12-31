# Training and Customer Success

Ingrid Kao | November 10, 2026

Start with **Training_and_Customer_Success.pdf**. Page 1 is my experience at a legal AI startup; pages 2-4 are sample materials for the fictional product Clause Harbor.

The supporting files make the sample session easy to follow:

- **Clause_Harbor_Independent_Review.txt**: the fictional NDA and the sample rules, without the conclusion. Hand this one to a first-time reviewer.
- **Clause_Harbor_Reference_Conclusion.txt**: the reference conclusion, for after the reviewer has recorded a first reading.
- **training_excerpt.txt**: the combined file, with the NDA, the rules and the facilitator reference.
- **feedback_form.md**: reusable feedback fields and severity guide.
- **sample_feedback_queue.csv**: six fictional scenarios for triage and follow-through discussion, each with its last update and, while it stays open, the date its next update is due.
- **queue_dates.py**: calculates those next update dates from the table below.
- **Training_and_Customer_Success.md**: editable text of the four-page document.

Save **queue_dates.py**, **README.md** and **sample_feedback_queue.csv** in the same folder. Back up the CSV and run `python3 queue_dates.py --check` to review the dates. Once the intervals are confirmed, run `python3 queue_dates.py` to update the CSV. The date check does not determine whether a case may be closed.

## Update cadence

These intervals are for the demonstration only; a real team would set its own. This table is the only place they are written: **queue_dates.py** reads it and fills **next_update_due** in the CSV.

| Severity | Business days from the last update to the next |
| --- | --- |
| S1 | 1 |
| S2 | 2 |
| S3 | 5 (once a week) |
| S4 | No fixed date: reviewed with the backlog |

- **next_update_due** is **last_update** plus the interval for the entry's severity. Business days run Monday to Friday; the sample keeps no holiday calendar.
- Only an entry marked **Closed** has no next update, so its date is blank, as is an S4 entry's. An entry still awaiting confirmation keeps its date. If a status or an S1 to S3 interval cannot be read, the script stops and leaves the CSV unchanged.
- Both commands check the whole CSV before anything is changed. They stop if a record has more or fewer fields than the header; if a quotation mark is not closed; if a column has no name, or two share one; or if a **feedback_id** is blank or used twice. The message names the record or the columns, and the CSV is left unchanged.
- New dates go into a working copy first. It is read back and compared with the original, and replaces the CSV only if nothing but the dates has changed. Columns you add yourself are kept.
- When an entry's severity changes, its **last_update** becomes the day of the change, and the next date counts from there.
- After editing the table or the CSV, run `python3 queue_dates.py`. `python3 queue_dates.py --check` lists any date that does not follow the table. It checks the file and its dates, not whether an entry may be closed.
