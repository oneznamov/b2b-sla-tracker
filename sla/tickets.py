import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Optional

from .calendar import WorkCalendar


@dataclass
class Ticket:
    id: str
    client: str
    component: str
    priority: str
    opened: datetime
    resolved: Optional[datetime]
    pauses: list  # (from, to) while waiting for the client; to=None if still waiting


def load_config(path):
    with open(path, encoding="utf-8") as f:
        config = json.load(f)
    return config, WorkCalendar(config["work_start"], config["work_end"], config["holidays"])


def read_tickets(tickets_path, pauses_path):
    def parse(value):
        return datetime.fromisoformat(value) if value else None

    pauses = defaultdict(list)
    with open(pauses_path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            pauses[r["ticket_id"]].append((parse(r["paused_from"]), parse(r["paused_to"])))
    with open(tickets_path, newline="", encoding="utf-8-sig") as f:
        tickets = [Ticket(r["ticket_id"], r["client"], r["component"], r["priority"],
                          parse(r["opened"]), parse(r["resolved"]), sorted(
                              pauses.get(r["ticket_id"], []), key=lambda p: p[0] or datetime.min))
                   for r in csv.DictReader(f)]
    validate(tickets, pauses)
    return tickets


def validate(tickets, pauses):
    """Bad dates would silently produce a good SLA, so they stop the report."""
    counts = Counter(t.id for t in tickets)
    errors = [f"{i}: duplicate ticket" for i, n in counts.items() if n > 1]
    errors += [f"{i}: pause for an unknown ticket" for i in pauses if i not in counts]
    for t in tickets:
        if t.opened is None:
            errors.append(f"{t.id}: no opening time")
        elif t.resolved and t.resolved < t.opened:
            errors.append(f"{t.id}: resolved before it was opened")
        if any(a is None or (b and b < a) for a, b in t.pauses):
            errors.append(f"{t.id}: pause has wrong dates")
    if errors:
        raise ValueError("; ".join(errors))


def evaluate(ticket, limit_hours, cal, now):
    """Returns (status, working time spent, deadline)."""
    stop = ticket.resolved or now
    paused, waiting, covered = timedelta(), False, ticket.opened
    for begin, end in ticket.pauses:
        waiting = waiting or (end is None and ticket.resolved is None)
        begin, end = max(begin, covered), min(end or stop, stop)
        if begin < end:  # overlapping pauses count once
            paused += cal.between(begin, end)
            covered = end
    limit = timedelta(hours=limit_hours)
    spent = cal.between(ticket.opened, stop) - paused
    deadline = cal.add(ticket.opened, limit + paused)
    if spent > limit:
        status = "Breached"
    elif ticket.resolved:
        status = "On time"
    elif waiting:
        status = "Waiting for client"
    elif spent >= limit * 0.75:
        status = "At risk"
    else:
        status = "In progress"
    return status, spent, deadline


def as_of(tickets, now):
    """The tickets as they were known at the given moment."""
    result = []
    for t in tickets:
        if t.opened <= now:
            resolved = t.resolved if t.resolved and t.resolved <= now else None
            pauses = [(a, b if b and b <= now else None) for a, b in t.pauses if a <= now]
            result.append(replace(t, resolved=resolved, pauses=pauses))
    return result


def needs_rca(tickets, repeat_count, window_days):
    """Critical tickets, and components with repeated serious incidents at one client."""
    result = {t.id: "Critical incident" for t in tickets if t.priority == "Critical"}
    groups = defaultdict(list)
    for t in tickets:
        if t.priority in ("Critical", "High"):
            groups[t.client, t.component].append(t)
    for group in groups.values():
        group.sort(key=lambda t: t.opened)
        for i in range(len(group) - repeat_count + 1):
            chunk = group[i:i + repeat_count]
            if chunk[-1].opened - chunk[0].opened <= timedelta(days=window_days):
                for t in chunk:
                    result.setdefault(t.id, "Recurring")
    return result


def summary(results):
    """{client: (closed, on time, share or None)} for resolved tickets."""
    closed, on_time = Counter(), Counter()
    for ticket, (status, _, _) in results:
        closed[ticket.client] += bool(ticket.resolved)
        on_time[ticket.client] += status == "On time"
    return {c: (n, on_time[c], on_time[c] / n if n else None) for c, n in closed.items()}
