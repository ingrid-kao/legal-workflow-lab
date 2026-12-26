"""Fill next_update_due in sample_feedback_queue.csv from the update cadence in README.md.

The intervals live in one place: the "Update cadence" table in README.md. This script reads that table and gives
each open entry its next update date, which is its last_update plus the interval for its severity, counted in
business days (Monday to Friday). Only an entry marked Closed, or a severity with no fixed interval, gets no date.

Keep queue_dates.py, README.md and sample_feedback_queue.csv in one folder. The script checks the arguments, the whole
table and every row before it writes, in both modes. It stops, and leaves the CSV as it was, if an argument is not
known, if a file is missing, if a severity is listed twice or not at all, if an interval is not a whole number of
days (S4 alone may say "No fixed date"), if a status is not in the list below, or if a date cannot be read.

usage: python3 queue_dates.py --check   list any date that does not follow the table, and exit 1 if there is one.
                                        This compares dates only. It does not confirm that an entry may be closed.
       python3 queue_dates.py           rewrite next_update_due in the CSV. Back up the CSV first.
"""
import csv
import datetime as dt
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
README, QUEUE = HERE / 'README.md', HERE / 'sample_feedback_queue.csv'
FILES_AT = 'https://ingridkao.com/lab/03_training/readme'
# sample_status values, compared without regard to case or extra spaces. Only Closed stops the schedule.
# "Closed pending confirmation" still waits on someone, so it keeps its next update.
OPEN = ('New', 'Triage', 'Assigned', 'Needs clarification', 'Ready for verification', 'Backlog',
        'Closed pending confirmation')
CLOSED = ('Closed',)
SEVERITIES = ('S1', 'S2', 'S3', 'S4')   # the severities of feedback_form.md; the table needs one row for each
NO_FIXED_DATE = 'no fixed date'         # how the README marks a severity without an interval
MAY_HAVE_NO_DATE = ('S4',)              # S1 to S3 always need a number
UNCHANGED = 'The CSV was not changed.'


def plain(text):
    return ' '.join(text.split()).casefold()


def need(path):
    if not path.is_file():
        sys.exit(f'{path.name} is not in the folder of queue_dates.py ({HERE}). Keep queue_dates.py, README.md and '
                 f'sample_feedback_queue.csv together in one folder. All three are listed at {FILES_AT}. '
                 f'Nothing was changed.')


def interval(sev, cell):
    """business days for one table cell, or None for no fixed date; the whole cell must be readable"""
    whole = re.fullmatch(r'(\d+)(?:\s*\([^()]*\))?', cell)          # 5, or 5 (once a week)
    if whole and int(whole.group(1)) > 0:
        return int(whole.group(1))
    if re.fullmatch(re.escape(NO_FIXED_DATE) + r'(?::.*)?', plain(cell)):
        if sev in MAY_HAVE_NO_DATE:
            return None
        sys.exit(f'README.md: {sev} needs an interval and its row says {cell!r}. "No fixed date" is for '
                 f'{" and ".join(MAY_HAVE_NO_DATE)} only. {UNCHANGED}')
    allowed = ', or "No fixed date"' if sev in MAY_HAVE_NO_DATE else ''
    sys.exit(f'README.md: the interval for {sev} is {cell!r}. Give a whole number of business days{allowed}; '
             f'a note may follow the number in brackets. {UNCHANGED}')


def cadence():
    """{severity: business days, or None for no fixed date}, read from the README's table"""
    text = README.read_text(encoding='utf-8')
    section = re.search(r'^## Update cadence\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not section:
        sys.exit(f'README.md has no "## Update cadence" section. {UNCHANGED}')
    cells = {}
    for sev, cell in re.findall(r'^\|[ \t]*(S\d+)[ \t]*\|[ \t]*([^|\n]*?)[ \t]*\|[ \t]*$', section.group(1), re.M):
        if sev not in SEVERITIES:
            sys.exit(f'README.md: the update cadence lists {sev}, which is not one of {", ".join(SEVERITIES)}. {UNCHANGED}')
        if sev in cells:
            sys.exit(f'README.md: the update cadence lists {sev} twice ({cells[sev]!r} and {cell!r}). '
                     f'Keep one row for each severity. {UNCHANGED}')
        cells[sev] = cell
    missing = [s for s in SEVERITIES if s not in cells]
    if missing:
        sys.exit(f'README.md: the update cadence has no row for {", ".join(missing)}. {UNCHANGED}')
    return {sev: interval(sev, cells[sev]) for sev in SEVERITIES}


def add_business_days(day, n):
    while n:
        day += dt.timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day


def closed(row):
    status = plain(row['sample_status'])
    if status in {plain(s) for s in CLOSED}:
        return True
    if status in {plain(s) for s in OPEN}:
        return False
    sys.exit(f"{row['feedback_id']}: sample_status {row['sample_status']!r} is not a known status. "
             f"Use one of: {', '.join(OPEN + CLOSED)}. {UNCHANGED}")


def due(row, table):
    severity = row['severity'].strip()
    if severity not in table:
        sys.exit(f"{row['feedback_id']}: severity {row['severity']!r} is not in the README's update cadence. {UNCHANGED}")
    try:
        last = dt.date.fromisoformat(row['last_update'].strip())
    except ValueError:                                         # 2026-11-31, say, or a blank
        sys.exit(f"{row['feedback_id']}: last_update {row['last_update']!r} is not a real date in YYYY-MM-DD form. "
                 f"{UNCHANGED}")
    if closed(row) or table[severity] is None:
        return ''
    return add_business_days(last, table[severity]).isoformat()


def main(args):
    unknown = [a for a in args if a != '--check']
    if unknown:                                                # --chek must not run as a rewrite
        sys.exit(f'queue_dates.py: unknown argument {unknown[0]!r}. Use --check to list dates that do not follow '
                 f'the table, or no argument to rewrite the dates. Nothing was read or changed.')
    check = '--check' in args
    need(README)
    need(QUEUE)
    table = cadence()
    with QUEUE.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    for column in ('feedback_id', 'severity', 'sample_status', 'last_update', 'next_update_due'):
        if column not in (fields or ()):
            sys.exit(f'sample_feedback_queue.csv has no {column} column. {UNCHANGED}')
    expected = [due(r, table) for r in rows]          # every row is checked before anything is written
    wrong = [(r['feedback_id'], r['next_update_due'], e) for r, e in zip(rows, expected) if r['next_update_due'] != e]
    if check:
        for fid, found, should in wrong:
            print(f'{fid}: next_update_due is {found or "blank"}, the table gives {should or "blank"}')
        print(f'{len(rows)} entries, {len(wrong)} dates off the table')
        return 1 if wrong else 0
    for r, e in zip(rows, expected):
        r['next_update_due'] = e
    with QUEUE.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator='\r\n')
        writer.writeheader()
        writer.writerows(rows)
    print(f'{len(rows)} entries, {len(wrong)} dates changed')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
