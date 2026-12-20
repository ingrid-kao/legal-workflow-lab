"""Fill next_update_due in sample_feedback_queue.csv from the update cadence in README.md.

The intervals live in one place: the "Update cadence" table in README.md. This script reads that table and gives
each open entry its next update date, which is its last_update plus the interval for its severity, counted in
business days (Monday to Friday). Only an entry marked Closed, or a severity with no fixed interval, gets no date.

The script checks every row before it writes. It stops, and leaves the CSV as it was, if a status is not in the list
below, if a severity is not in the table, or if an S1 to S3 interval is not a whole number of days.

usage: python3 queue_dates.py           rewrite next_update_due in the CSV
       python3 queue_dates.py --check   list any date that does not follow the table, and exit 1 if there is one.
                                        This compares dates only. It does not confirm that an entry may be closed.
"""
import csv
import datetime as dt
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
README, QUEUE = HERE / 'README.md', HERE / 'sample_feedback_queue.csv'
# sample_status values, compared without regard to case or extra spaces. Only Closed stops the schedule.
# "Closed pending confirmation" still waits on someone, so it keeps its next update.
OPEN = ('New', 'Triage', 'Assigned', 'Needs clarification', 'Ready for verification', 'Backlog',
        'Closed pending confirmation')
CLOSED = ('Closed',)
NO_FIXED_DATE = 'no fixed date'   # how the README marks a severity without an interval (S4)


def plain(text):
    return ' '.join(text.split()).casefold()


def cadence():
    """{severity: business days, or None for no fixed date}, read from the README's table"""
    text = README.read_text(encoding='utf-8')
    section = re.search(r'^## Update cadence\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not section:
        sys.exit('README.md has no "## Update cadence" section')
    table = {}
    for sev, days in re.findall(r'^\| (S\d) \| ([^|\n]+?) \|$', section.group(1), re.M):
        number = re.match(r'\d+', days)
        if number and int(number.group(0)) > 0:
            table[sev] = int(number.group(0))
        elif plain(days).startswith(NO_FIXED_DATE):
            table[sev] = None
        else:
            sys.exit(f'README.md: the interval for {sev} is {days!r}. Give a whole number of business days, '
                     f'or "No fixed date". The CSV was not changed.')
    if not table:
        sys.exit('the "Update cadence" section has no severity rows')
    return table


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
             f"Use one of: {', '.join(OPEN + CLOSED)}. The CSV was not changed.")


def due(row, table):
    severity = row['severity'].strip()
    if severity not in table:
        sys.exit(f"{row['feedback_id']}: severity {row['severity']!r} is not in the README's update cadence")
    try:
        last = dt.date.fromisoformat(row['last_update'].strip())
    except ValueError:                                         # 2026-11-31, say, or a blank
        sys.exit(f"{row['feedback_id']}: last_update {row['last_update']!r} is not a real date in YYYY-MM-DD form")
    if closed(row) or table[severity] is None:
        return ''
    return add_business_days(last, table[severity]).isoformat()


def main(check):
    table = cadence()
    with QUEUE.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    for column in ('severity', 'sample_status', 'last_update', 'next_update_due'):
        if column not in (fields or ()):
            sys.exit(f'sample_feedback_queue.csv has no {column} column')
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
    sys.exit(main('--check' in sys.argv[1:]))
