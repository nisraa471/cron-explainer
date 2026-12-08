#!/usr/bin/env python3
"""cron-explainer: turn a 5-field cron expression into plain English
and list its next run times. Standard library only."""

import argparse
import sys
from datetime import datetime, timedelta

MONTH_NAMES = ["jan", "feb", "mar", "apr", "may", "jun",
               "jul", "aug", "sep", "oct", "nov", "dec"]
DAY_NAMES = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]
MONTH_FULL = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
DAY_FULL = ["Sunday", "Monday", "Tuesday", "Wednesday",
            "Thursday", "Friday", "Saturday"]

# (name, min, max, name aliases or None)
FIELDS = [
    ("minute", 0, 59, None),
    ("hour", 0, 23, None),
    ("day of month", 1, 31, None),
    ("month", 1, 12, MONTH_NAMES),
    ("day of week", 0, 7, DAY_NAMES),  # 7 is also Sunday
]

MACROS = {
    "@yearly": "0 0 1 1 *", "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *", "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *", "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


class CronError(ValueError):
    """Raised when an expression cannot be parsed."""


def _value(token, lo, hi, names, field):
    """Convert a single token (number or name) to an int within range."""
    tok = token.lower()
    if names and tok in names:
        return names.index(tok) + (1 if field == "month" else 0)
    if not tok.isdigit():
        raise CronError(f"bad value '{token}' in {field}")
    n = int(tok)
    if not lo <= n <= hi:
        raise CronError(f"{field} value {n} out of range {lo}-{hi}")
    return n


def parse_field(text, field_index):
    """Parse one cron field into a sorted set of allowed integers."""
    field, lo, hi, names = FIELDS[field_index]
    values = set()
    for part in text.split(","):
        if not part:
            raise CronError(f"empty list item in {field}")
        step = 1
        if "/" in part:
            part, step_txt = part.split("/", 1)
            if not step_txt.isdigit() or int(step_txt) == 0:
                raise CronError(f"bad step '{step_txt}' in {field}")
            step = int(step_txt)
        if part == "*":
            start, end = lo, hi
        elif "-" in part:
            a, b = part.split("-", 1)
            start, end = _value(a, lo, hi, names, field), _value(b, lo, hi, names, field)
            if start > end:
                raise CronError(f"range {part} is backwards in {field}")
        else:
            start = _value(part, lo, hi, names, field)
            # "5/15" means "from 5 to the max, every 15"
            end = hi if step > 1 else start
        values.update(range(start, end + 1, step))
    if field == "day of week" and 7 in values:
        values.discard(7)
        values.add(0)
    return sorted(values)


class Cron:
    """A parsed cron expression."""

    def __init__(self, expr):
        self.source = expr.strip()
        expanded = MACROS.get(self.source.lower(), self.source)
        parts = expanded.split()
        if len(parts) != 5:
            raise CronError(f"expected 5 fields, got {len(parts)}")
        self.raw = parts
        self.minutes, self.hours, self.days, self.months, self.weekdays = (
            [set(parse_field(p, i)) for i, p in enumerate(parts)])
        # Classic cron rule: if both day fields are restricted, either may match.
        self.dom_star = parts[2].startswith("*")
        self.dow_star = parts[4].startswith("*")

    def day_matches(self, dt):
        dom = dt.day in self.days
        dow = (dt.isoweekday() % 7) in self.weekdays
        if self.dom_star or self.dow_star:
            return dom and dow
        return dom or dow

    def matches(self, dt):
        return (dt.minute in self.minutes and dt.hour in self.hours
                and dt.month in self.months and self.day_matches(dt))

    def next_runs(self, start, count=5, max_days=366 * 5):
        """Return the next `count` datetimes strictly after `start`."""
        results = []
        dt = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
        limit = start + timedelta(days=max_days)
        while len(results) < count and dt <= limit:
            # Skip whole days/hours quickly when they can't match.
            if dt.month not in self.months or not self.day_matches(dt):
                dt = (dt + timedelta(days=1)).replace(hour=0, minute=0)
                continue
            if dt.hour not in self.hours:
                dt = (dt + timedelta(hours=1)).replace(minute=0)
                continue
            if dt.minute in self.minutes:
                results.append(dt)
            dt += timedelta(minutes=1)
        return results

    def explain(self):
        """Build a plain-English description."""
        m, h, dom, mon, dow = self.raw
        return " ".join(filter(None, [
            _time_phrase(m, h, self.minutes, self.hours),
            _day_phrase(dom, dow, self.days, self.weekdays),
            _month_phrase(mon, self.months),
        ])).strip() + "."


def _join(items):
    items = list(items)
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def _step(text):
    """Return the step number for '*/n' fields, else None."""
    if text.startswith("*/"):
        return int(text[2:])
    return None


def _time_phrase(m, h, minutes, hours):
    if m == "*" and h == "*":
        return "Every minute"
    if _step(m) and h == "*":
        return f"Every {_step(m)} minutes"
    hrs = sorted(hours)
    contiguous = hrs == list(range(hrs[0], hrs[-1] + 1))
    if (m == "*" or _step(m)) and contiguous and len(hrs) > 1:
        every = "Every minute" if m == "*" else f"Every {_step(m)} minutes"
        return f"{every} between {hrs[0]:02d}:00 and {hrs[-1]:02d}:59"
    if m == "*":
        return f"Every minute during hour(s) {_join(str(x) for x in sorted(hours))}"
    if h == "*":
        return f"At minute {_join(str(x) for x in sorted(minutes))} of every hour"
    if _step(h) and len(minutes) == 1:
        return f"At minute {next(iter(minutes))} every {_step(h)} hours"
    if len(minutes) * len(hours) <= 6:
        times = [f"{hh:02d}:{mm:02d}" for hh in sorted(hours) for mm in sorted(minutes)]
        return "At " + _join(times)
    return (f"At minute {_join(str(x) for x in sorted(minutes))} "
            f"past hour {_join(str(x) for x in sorted(hours))}")


def _day_phrase(dom, dow, days, weekdays):
    dow_text = None
    if not dow.startswith("*"):
        wd = sorted(weekdays)
        if wd == [1, 2, 3, 4, 5]:
            dow_text = "on weekdays"
        elif wd == [0, 6]:
            dow_text = "on weekends"
        else:
            dow_text = "on " + _join(DAY_FULL[d] for d in wd)
    dom_text = None
    if not dom.startswith("*"):
        dom_text = "on day " + _join(str(d) for d in sorted(days)) + " of the month"
    elif _step(dom):
        dom_text = f"every {_step(dom)} days"
    if dom_text and dow_text:
        return f"{dom_text} or {dow_text}"
    return dom_text or dow_text or ""


def _month_phrase(mon, months):
    if mon == "*":
        return ""
    if _step(mon):
        return f"every {_step(mon)} months"
    return "in " + _join(MONTH_FULL[x - 1] for x in sorted(months))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Explain a cron expression and show its next run times.")
    parser.add_argument("expression", help='cron expression, e.g. "*/15 9-17 * * mon-fri"')
    parser.add_argument("-n", "--count", type=int, default=5,
                        help="how many upcoming runs to show (default 5)")
    parser.add_argument("--from", dest="start",
                        help="start time as YYYY-MM-DDTHH:MM (default: now)")
    args = parser.parse_args(argv)

    try:
        cron = Cron(args.expression)
        start = datetime.fromisoformat(args.start) if args.start else datetime.now()
    except (CronError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(cron.explain())
    runs = cron.next_runs(start, args.count)
    if not runs:
        print("No upcoming runs found (the date may never occur).")
    for dt in runs:
        print("  " + dt.strftime("%a %Y-%m-%d %H:%M"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
