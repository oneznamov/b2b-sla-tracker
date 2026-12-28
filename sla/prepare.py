"""Builds data/ from the event log: python -m sla.prepare incident_event_log.zip

Source: https://doi.org/10.24432/C57S4H (UCI Machine Learning Repository, CC BY 4.0).
Keeps incidents opened in May 2016 at the five busiest locations. A pause is the
time between "Awaiting User Info" and the next event with another state.
"""
import csv
import io
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
WAITING = "Awaiting User Info"


def parse(value):
    return None if value == "?" else datetime.strptime(value, "%d/%m/%Y %H:%M")


def iso(value):
    return value.isoformat(timespec="minutes") if value else ""


def write(name, header, rows):
    with open(DATA / name, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([header, *rows])


def main(source):
    incidents = defaultdict(list)
    with zipfile.ZipFile(source) as z, z.open(z.namelist()[0]) as raw:
        for r in csv.DictReader(io.TextIOWrapper(raw, "utf-8-sig")):
            opened = parse(r["opened_at"])
            if (opened.year, opened.month) == (2016, 5) and r["location"] != "?":
                incidents[r["number"]].append(r)
    busiest = {c for c, _ in Counter(e[-1]["location"] for e in incidents.values()).most_common(5)}

    tickets, pauses, skipped = [], [], 0
    for number, events in sorted(incidents.items()):
        last = events[-1]
        if last["location"] not in busiest:
            continue
        opened, resolved = parse(last["opened_at"]), parse(last["resolved_at"])
        if resolved is None or resolved < opened:
            skipped += 1
            continue
        tickets.append([number, last["location"], last["category"], last["priority"].split(" - ")[1],
                        iso(opened), iso(resolved)])
        begin = None
        for e in events:
            moment = parse(e["sys_updated_at"])
            if e["incident_state"] == WAITING:
                begin = begin or moment
            elif begin:
                if moment > begin:
                    pauses.append([number, iso(begin), iso(moment)])
                begin = None
    DATA.mkdir(exist_ok=True)
    write("tickets.csv", ["ticket_id", "client", "component", "priority", "opened", "resolved"], tickets)
    write("pauses.csv", ["ticket_id", "paused_from", "paused_to"], pauses)
    print(f"{len(tickets)} tickets, {len(pauses)} pauses, {skipped} skipped: no valid resolution time")


if __name__ == "__main__":
    main(sys.argv[1])
