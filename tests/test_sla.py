from datetime import datetime as dt
from datetime import timedelta

import pytest

from sla.calendar import WorkCalendar
from sla.tickets import Ticket, as_of, evaluate, needs_rca, read_tickets, summary

# 2026-04-30 is a Thursday, 05-01 a holiday, 05-02/03 a weekend.
CAL = WorkCalendar("09:00", "18:00", ["2026-05-01"])


def H(n):
    return timedelta(hours=n)


def ticket(opened, resolved=None, pauses=(), priority="High", id="1"):
    return Ticket(id, "C", "K", priority, opened, resolved, list(pauses))


@pytest.mark.parametrize("a, b, hours", [
    (dt(2026, 4, 29, 10), dt(2026, 4, 29, 12), 2),
    (dt(2026, 4, 29, 7), dt(2026, 4, 29, 20), 9),
    (dt(2026, 4, 30, 17), dt(2026, 5, 4, 10), 2),
    (dt(2026, 5, 2, 10), dt(2026, 5, 3, 10), 0),
])
def test_between(a, b, hours):
    assert CAL.between(a, b) == H(hours)


def test_deadline_skips_holiday_and_weekend():
    assert CAL.add(dt(2026, 4, 30, 17), H(2)) == dt(2026, 5, 4, 10)
    assert CAL.add(dt(2026, 4, 29, 9), H(9)) == dt(2026, 4, 29, 18)


def test_exactly_on_limit_is_on_time():
    t = ticket(dt(2026, 4, 29, 9), dt(2026, 4, 29, 15))
    assert evaluate(t, 6, CAL, dt(2026, 5, 5))[0] == "On time"
    t.resolved += timedelta(minutes=1)
    assert evaluate(t, 6, CAL, dt(2026, 5, 5))[0] == "Breached"


def test_pause_moves_deadline_and_overlap_counts_once():
    t = ticket(dt(2026, 4, 29, 9), dt(2026, 4, 29, 17),
               [(dt(2026, 4, 29, 10), dt(2026, 4, 29, 12)), (dt(2026, 4, 29, 11), dt(2026, 4, 29, 13))])
    assert evaluate(t, 6, CAL, dt(2026, 5, 5)) == ("On time", H(5), dt(2026, 4, 29, 18))


def test_open_statuses():
    start = dt(2026, 4, 29, 9)
    assert evaluate(ticket(start), 4, CAL, dt(2026, 4, 29, 10))[0] == "In progress"
    assert evaluate(ticket(start), 4, CAL, dt(2026, 4, 29, 12))[0] == "At risk"
    assert evaluate(ticket(start), 4, CAL, dt(2026, 4, 29, 14))[0] == "Breached"
    waiting = ticket(start, pauses=[(dt(2026, 4, 29, 10), None)])
    assert evaluate(waiting, 4, CAL, dt(2026, 4, 30, 17))[:2] == ("Waiting for client", H(1))


def test_rca_rules():
    days = [1, 10, 20]
    repeated = [ticket(dt(2026, 4, d), id=str(d)) for d in days]
    assert set(needs_rca(repeated, 3, 30)) == {"1", "10", "20"}
    assert needs_rca(repeated, 3, 15) == {}
    minor = [ticket(dt(2026, 4, d), id=str(d), priority="Low") for d in days]
    assert needs_rca(minor, 3, 30) == {}
    assert needs_rca([ticket(dt(2026, 4, 1), priority="Critical")], 3, 30) == {"1": "Critical incident"}


def test_summary_ignores_open_tickets():
    done = ticket(dt(2026, 4, 29, 9), dt(2026, 4, 29, 10))
    late = ticket(dt(2026, 4, 29, 9), dt(2026, 4, 30, 17))
    results = [(t, evaluate(t, 6, CAL, dt(2026, 4, 29, 10))) for t in (done, late, ticket(dt(2026, 4, 29, 9)))]
    assert summary(results) == {"C": (2, 1, 0.5)}


@pytest.mark.parametrize("ticket_rows, pause_rows, message", [
    ("1,C,K,High,2026-04-29T10:00,2026-04-29T09:00\n", "", "resolved before"),
    ("1,C,K,High,2026-04-29T10:00,\n" * 2, "", "duplicate"),
    ("1,C,K,High,,\n", "", "no opening time"),
    ("1,C,K,High,2026-04-29T10:00,\n", "2,2026-04-29T10:00,\n", "unknown ticket"),
    ("1,C,K,High,2026-04-29T10:00,\n", "1,2026-04-29T12:00,2026-04-29T11:00\n", "wrong dates"),
])
def test_bad_input_stops_the_report(tmp_path, ticket_rows, pause_rows, message):
    (tmp_path / "t.csv").write_text("ticket_id,client,component,priority,opened,resolved\n" + ticket_rows)
    (tmp_path / "p.csv").write_text("ticket_id,paused_from,paused_to\n" + pause_rows)
    with pytest.raises(ValueError, match=message):
        read_tickets(tmp_path / "t.csv", tmp_path / "p.csv")


def test_as_of_hides_what_happened_later():
    now = dt(2026, 4, 29, 12)
    pause = (dt(2026, 4, 29, 11), dt(2026, 4, 29, 13))
    known = as_of([ticket(dt(2026, 4, 29, 9), dt(2026, 4, 29, 15), [pause]), ticket(dt(2026, 4, 29, 14))], now)
    assert len(known) == 1
    assert known[0].resolved is None
    assert known[0].pauses == [(dt(2026, 4, 29, 11), None)]
    assert evaluate(known[0], 6, CAL, now)[:2] == ("Waiting for client", H(2))
