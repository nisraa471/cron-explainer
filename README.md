# cron-explainer

A tiny, dependency-free Python CLI that turns a 5-field cron expression into
plain English and lists its next run times — handy for sanity-checking a
crontab line before you deploy it.

## Features

- Supports `*`, lists (`1,15`), ranges (`9-17`), steps (`*/10`, `5/20`)
- Month and weekday names (`jan`, `mon-fri`), `7` as Sunday
- Macros: `@hourly`, `@daily`, `@weekly`, `@monthly`, `@yearly`
- Classic cron day rule: when both day-of-month and day-of-week are set, either may match
- Handles leap days and reports dates that never occur (e.g. Feb 31)

## Install / run

Requires Python 3.8+. No packages needed.

```bash
git clone https://github.com/nisraa471/cron-explainer.git
cd cron-explainer
python cron_explainer.py "<expression>" [-n COUNT] [--from YYYY-MM-DDTHH:MM]
```

## Example

```text
$ python cron_explainer.py "*/15 9-17 * * mon-fri" --from 2026-12-08T10:07 -n 3
Every 15 minutes between 09:00 and 17:59 on weekdays.
  Tue 2026-12-08 10:15
  Tue 2026-12-08 10:30
  Tue 2026-12-08 10:45

$ python cron_explainer.py "0 0 1,15 * *" -n 2 --from 2026-12-08T10:07
At 00:00 on day 1 and 15 of the month.
  Tue 2026-12-15 00:00
  Fri 2027-01-01 00:00
```

Invalid expressions print an error and exit with status 2.

## Tests

```bash
python -m unittest -v
```

## License

MIT — see [LICENSE](LICENSE).
