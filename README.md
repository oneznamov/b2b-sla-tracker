# SLA tracker for B2B support

Sector: B2B, system support for wholesale suppliers. The clients and tickets are fictional.

The script reads a list of tickets, calculates the working time spent and creates an Excel report: SLA compliance by client, the deadline and status of each ticket, and flags for root cause analysis (RCA).

## Rules

- Time runs only during working hours, excluding weekends and holidays.
- While the team waits for the client, the clock stops and the deadline moves.
- "At risk" means at least 75% of the time is used.
- RCA is needed for every critical incident, and when the same component fails for a client 3 times in 30 days.

| Priority | Limit, working hours |
|---|---|
| Critical | 2 |
| High | 6 |
| Medium | 18 |
| Low | 45 |

Limits, working hours, holidays and RCA rules are set in `config.json`.

## Running it

```bash
pip install -r requirements.txt
python -m sla --now 2026-05-04T12:00
python -m pytest
```

Without `--now`, open tickets are evaluated at the current time. Sample output: `examples/sla.xlsx`.

Tickets come from `data/tickets.csv` and pauses from `data/pauses.csv`. An empty `paused_to` means the client has not replied yet.

## Design decisions

- **Working time is calculated by intervals, not minute by minute.** The result is exact and long tickets do not slow the report down.
- **Pauses are stored separately.** It is clear when the team was waiting. Overlapping pauses count once.
- **Exactly on the limit is on time.** A breach starts after the limit has passed.
- **Inconsistent dates stop the report.** A ticket closed before it was opened would give zero hours and a falsely good SLA.
- **Open tickets are not part of the percentage.** Their status is on the "Tickets" sheet.

Limitation: one working schedule and one time zone for the whole team.
