# SLA tracker for IT support

Sector: B2B, IT services. Real incidents from the ServiceNow system of an IT company, May 2016. The publisher anonymised the names, so clients appear as locations.

The script reads a list of tickets, calculates the working time spent and creates an Excel report: SLA compliance by client, the deadline and status of each ticket, and flags for root cause analysis (RCA).

## Rules

- Time runs only during working hours, excluding weekends and holidays.
- While the team waits for the client, the clock stops and the deadline moves.
- "At risk" means at least 75% of the time is used.
- RCA is needed for every critical incident, and when the same component has 3 Critical or High incidents at one client within 30 days.

| Priority | Limit, working hours |
|---|---|
| Critical | 4 |
| High | 8 |
| Moderate | 30 |
| Low | 50 |

These limits and the 08:00–18:00 working day are example settings, not the company's actual contract. Change them, the holidays and the RCA rules in `config.json`.

## Running it

```bash
pip install -r requirements.txt
python -m sla --now 2016-05-31T18:00
python -m pytest
```

`--now` shows the tickets as they were known at that moment: later events are ignored. Without it, the current time is used. Sample output: `examples/sla.xlsx`.

Tickets come from `data/tickets.csv` and pauses from `data/pauses.csv`. An empty `paused_to` means the client has not replied yet.

## Design decisions

- **Working time is calculated by intervals, not minute by minute.** The result is exact and long tickets do not slow the report down.
- **Pauses are stored separately.** It is clear when the team was waiting. Overlapping pauses count once.
- **Exactly on the limit is on time.** A breach starts after the limit has passed.
- **Inconsistent dates stop the report.** A ticket closed before it was opened would give zero hours and a falsely good SLA.
- **Open tickets are not part of the percentage.** Their status is on the "Tickets" sheet.

Limitation: one working schedule and one time zone for the whole team.

## Data

Amaral, C., Fantinato, M., Peres, S. (2018). [Incident management process enriched event log](https://doi.org/10.24432/C57S4H). UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Changes: the sample keeps incidents opened in May 2016 at the five busiest locations. Pauses are derived from the "Awaiting User Info" status. 212 incidents without a valid resolution time are left out. `python -m sla.prepare incident_event_log.zip` rebuilds `data/`.
