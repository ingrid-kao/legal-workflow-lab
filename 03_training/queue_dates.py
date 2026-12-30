"""Fill next_update_due in sample_feedback_queue.csv from the update cadence in README.md.

The intervals live in one place: the "Update cadence" table in README.md. This script reads that table and gives
each open entry its next update date, which is its last_update plus the interval for its severity, counted in
business days (Monday to Friday). Only an entry marked Closed, or a severity with no fixed interval, gets no date.

Keep queue_dates.py, README.md and sample_feedback_queue.csv in one folder. The script checks the arguments, the whole
table and every row before it writes, in both modes. It stops, and leaves the CSV as it was, if an argument is not
known, if a file is missing, if a severity is listed twice or not at all, if an interval is not a whole number of
days (S4 alone may say "No fixed date"), if a status is not in the list below, or if a date cannot be read. It also
stops if the CSV itself is not whole: a record with more or fewer fields than the header, a quotation mark that is not
closed, a column without a name or two with the same name, a feedback_id that is blank or used twice.

New dates never go straight into the CSV. They go into a working copy in the same folder, which is closed, read back
and compared with the original, and takes its place only if nothing but the dates has changed.

usage: python3 queue_dates.py --check   list any date that does not follow the table, and exit 1 if there is one.
                                        This checks the file and its dates. It does not confirm that an entry may be
                                        closed.
       python3 queue_dates.py           rewrite next_update_due in the CSV. Back up the CSV first.
"""
import codecs
import contextlib
import csv
import datetime as dt
import io
import os
import pathlib
import re
import shutil
import sys
import tempfile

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
COLUMNS = ('feedback_id', 'severity', 'sample_status', 'last_update', 'next_update_due')   # others are kept as they are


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


def brief(text):
    """a cell or a column name as a message shows it, cut short so that a message never repeats a long note"""
    return text if len(text) <= 40 else text[:37] + '...'


def records(data):
    """(header, records) of the CSV as lists of cells. A comma, a line break or a doubled quotation mark inside a
    quoted cell belongs to that cell. Stops at anything that would put a value under the wrong column."""
    try:
        text = data.decode('utf-8-sig')                        # with or without the mark Excel puts at the start
    except UnicodeDecodeError:
        sys.exit(f'{QUEUE.name} is not UTF-8 text. Save it as CSV UTF-8 and run again. {UNCHANGED}')
    rows, lines, reader = [], [], csv.reader(io.StringIO(text, newline=''), strict=True)
    try:
        start = 1
        for cells in reader:
            if cells:                                          # an empty line is not a record
                rows.append(cells)
                lines.append(start)
            start = reader.line_num + 1
    except csv.Error:
        where = f'Record {len(rows)}' if rows else 'The header'
        sys.exit(f'{where} in {QUEUE.name}, which starts on line {start}, has a quotation mark that is not closed, or '
                 f'text right after a closing one. Check the quotation marks from that line on. {UNCHANGED}')
    if not rows:
        sys.exit(f'{QUEUE.name} is empty. {UNCHANGED}')
    header, names, problems = rows[0], [' '.join(name.split()) for name in rows[0]], []
    for i, name in enumerate(names, 1):
        if not name:
            problems.append(f'Column {i} has no name. Give each column a name and run the check again.')
        elif name in names[:i - 1]:
            first = names.index(name) + 1
            problems.append(f'Columns {first} and {i} both use {brief(name)}. Give each column a distinct name and run '
                            f'the check again.')
    problems = problems or [f'{QUEUE.name} has no {column} column.' for column in COLUMNS if column not in header]
    if not problems:
        ids, at = {}, header.index('feedback_id')
        for n, (cells, line) in enumerate(zip(rows[1:], lines[1:]), 1):
            if len(cells) != len(header):
                which = 'extra' if len(cells) > len(header) else 'missing'
                problems.append(f'Record {n} in {QUEUE.name} (line {line}) has {len(cells)} fields. The header has '
                                f'{len(header)}. Check the {which} field{"s" * (abs(len(cells) - len(header)) > 1)}.')
            elif not cells[at].strip():
                problems.append(f'Record {n} in {QUEUE.name} (line {line}) has no feedback_id.')
            elif ids.setdefault(cells[at].strip(), n) != n:
                problems.append(f'Records {ids[cells[at].strip()]} and {n} in {QUEUE.name} both use feedback_id '
                                f'{brief(cells[at].strip())!r}.')
    if problems:
        more = [f'And {len(problems) - 10} more.'] if len(problems) > 10 else []
        sys.exit('\n'.join(problems[:10] + more + [UNCHANGED]))
    return header, rows[1:]


def save(path, before, header, rows, dates):
    """put the new dates in place in one step; if any part of this fails, the CSV is still the one that was read"""
    at, out, copy = header.index('next_update_due'), io.StringIO(newline=''), None
    first_line = before.partition(b'\n')
    csv.writer(out, lineterminator='\n' if first_line[1] and not first_line[0].endswith(b'\r') else '\r\n').writerows(
        [header] + [cells[:at] + [date] + cells[at + 1:] for cells, date in zip(rows, dates)])
    mark = codecs.BOM_UTF8 if before.startswith(codecs.BOM_UTF8) else b''
    try:
        if not os.access(path, os.W_OK):
            raise OSError('the file is read-only')
        handle, copy = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
        with os.fdopen(handle, 'wb') as f:
            f.write(mark + out.getvalue().encode('utf-8'))
            f.flush()
            os.fsync(f.fileno())
        header_again, again = records(pathlib.Path(copy).read_bytes())
        if header_again != header or len(again) != len(rows) or any(
                new[:at] + new[at + 1:] != old[:at] + old[at + 1:] or new[at] != date
                for new, old, date in zip(again, rows, dates)):
            raise OSError('the working copy did not match the original')
        if path.read_bytes() != before:
            sys.exit(f'{QUEUE.name} was changed by someone else while this script was running. Nothing was written. '
                     f'Run the script again to read the new version.')
        if hasattr(os, 'chown'):                               # the same group as before, so a shared file stays shared
            with contextlib.suppress(PermissionError):
                os.chown(copy, -1, path.stat().st_gid)
        shutil.copymode(path, copy)
        os.replace(copy, path)
        copy = None
    except OSError as e:
        kept = path.is_file() and path.read_bytes() == before
        sys.exit(f'The new dates were not saved to {QUEUE.name}: {e.strerror or e}. '
                 f'{UNCHANGED if kept else "Compare the CSV with your backup before you use it."}')
    finally:
        if copy and os.path.exists(copy):
            os.remove(copy)


def closed(row):
    status = plain(row['sample_status'])
    if status in {plain(s) for s in CLOSED}:
        return True
    if status in {plain(s) for s in OPEN}:
        return False
    sys.exit(f"{row['feedback_id']}: sample_status {brief(row['sample_status'])!r} is not a known status. "
             f"Use one of: {', '.join(OPEN + CLOSED)}. {UNCHANGED}")


def due(row, table):
    severity = row['severity'].strip()
    if severity not in table:
        sys.exit(f"{row['feedback_id']}: severity {brief(row['severity'])!r} is not in the README's update cadence. "
                 f"{UNCHANGED}")
    try:
        last = dt.date.fromisoformat(row['last_update'].strip())
    except ValueError:                                         # 2026-11-31, say, or a blank
        sys.exit(f"{row['feedback_id']}: last_update {brief(row['last_update'])!r} is not a real date in YYYY-MM-DD "
                 f"form. {UNCHANGED}")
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
    path = QUEUE.resolve()
    before = path.read_bytes()
    header, cells = records(before)
    rows = [dict(zip(header, c)) for c in cells]
    expected = [due(r, table) for r in rows]          # every row is checked before anything is written
    wrong = [(r['feedback_id'], r['next_update_due'], e) for r, e in zip(rows, expected) if r['next_update_due'] != e]
    if check:
        for fid, found, should in wrong:
            print(f'{fid}: next_update_due is {found or "blank"}, the table gives {should or "blank"}')
        print(f'{len(rows)} entries, {len(wrong)} dates off the table')
        return 1 if wrong else 0
    if wrong:                                         # with nothing to correct, the CSV is left alone
        save(path, before, header, cells, expected)
    print(f'{len(rows)} entries, {len(wrong)} dates changed')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
