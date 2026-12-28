import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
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
        return [Ticket(r["ticket_id"], r["client"], r["component"], r["priority"],
                       parse(r["opened"]), parse(r["resolved"]), sorted(
                           pauses[r["ticket_id"]], key=lambda p: p[0]))
                for r in csv.DictReader(f)]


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
        status = "Порушено"
    elif ticket.resolved:
        status = "Вчасно"
    elif waiting:
        status = "Очікує клієнта"
    elif spent >= limit * 0.75:
        status = "Під ризиком"
    else:
        status = "В роботі"
    return status, spent, deadline


def needs_rca(tickets, repeat_count, window_days):
    """Critical tickets, and components that fail repeatedly at one client."""
    result = {t.id: "Критичний інцидент" for t in tickets if t.priority == "Critical"}
    groups = defaultdict(list)
    for t in tickets:
        groups[t.client, t.component].append(t)
    for group in groups.values():
        group.sort(key=lambda t: t.opened)
        for i in range(len(group) - repeat_count + 1):
            chunk = group[i:i + repeat_count]
            if chunk[-1].opened - chunk[0].opened <= timedelta(days=window_days):
                for t in chunk:
                    result.setdefault(t.id, "Повторюється")
    return result


def summary(results):
    """{client: (closed, on time, share or None)} for resolved tickets."""
    closed, on_time = Counter(), Counter()
    for ticket, (status, _, _) in results:
        closed[ticket.client] += bool(ticket.resolved)
        on_time[ticket.client] += status == "Вчасно"
    return {c: (n, on_time[c], on_time[c] / n if n else None) for c, n in closed.items()}
