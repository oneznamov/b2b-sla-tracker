import argparse
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .tickets import as_of, evaluate, load_config, needs_rca, read_tickets, summary

ROOT = Path(__file__).resolve().parent.parent
COLORS = {"Breached": "F6C9C4", "At risk": "FBE5B6", "On time": "CFE8D3"}

parser = argparse.ArgumentParser(description="SLA compliance report")
parser.add_argument("--tickets", type=Path, default=ROOT / "data" / "tickets.csv")
parser.add_argument("--pauses", type=Path, default=ROOT / "data" / "pauses.csv")
parser.add_argument("--config", type=Path, default=ROOT / "config.json")
parser.add_argument("--now", type=datetime.fromisoformat, default=None, help="YYYY-MM-DDTHH:MM")
parser.add_argument("--out", type=Path, default=Path("examples/sla.xlsx"))
args = parser.parse_args()

config, cal = load_config(args.config)
try:
    tickets = read_tickets(args.tickets, args.pauses)
except (OSError, ValueError) as error:
    parser.error(str(error))
unknown = {t.priority for t in tickets} - set(config["sla_hours"])
if unknown:
    parser.error(f"Unknown priorities: {', '.join(sorted(unknown))}")
now = args.now or datetime.now()
tickets = as_of(tickets, now)
results = [(t, evaluate(t, config["sla_hours"][t.priority], cal, now)) for t in tickets]
rca = needs_rca(tickets, config["rca_repeat_count"], config["rca_window_days"])

wb = Workbook()
ws = wb.active
ws.title = "Summary"
ws.append(["Client", "Closed", "On time", "SLA met"])
for client, (closed, on_time, share) in summary(results).items():
    ws.append([client, closed, on_time, share if share is not None else "–"])
    ws.cell(ws.max_row, 4).number_format = "0%"
    print(f"{client}: {on_time} of {closed} on time")

ws = wb.create_sheet("Tickets")
ws.append(["Ticket", "Client", "Component", "Priority", "Opened", "Deadline", "Closed",
           "Spent, working h", "SLA, working h", "Status", "RCA needed"])
for t, (status, spent, deadline) in results:
    ws.append([t.id, t.client, t.component, t.priority, t.opened, deadline, t.resolved,
               round(spent.total_seconds() / 3600, 2), config["sla_hours"][t.priority],
               status, rca.get(t.id, "")])
    if status in COLORS:
        ws.cell(ws.max_row, 10).fill = PatternFill("solid", fgColor=COLORS[status])
    for col in (5, 6, 7):
        ws.cell(ws.max_row, col).number_format = "dd.mm.yyyy hh:mm"
ws.auto_filter.ref = ws.dimensions
for ws in wb:
    ws.freeze_panes = "A2"
    for i, cell in enumerate(ws[1], 1):
        cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="E8EEF4")
        ws.column_dimensions[get_column_letter(i)].width = 21
args.out.parent.mkdir(parents=True, exist_ok=True)
wb.save(args.out)
