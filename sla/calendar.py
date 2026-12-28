"""Working-time arithmetic. All times are local times of the support team."""
from datetime import date, datetime, time, timedelta


class WorkCalendar:
    def __init__(self, start, end, holidays=()):
        self.start, self.end = time.fromisoformat(start), time.fromisoformat(end)
        if self.start >= self.end:
            raise ValueError("work_start must be before work_end")
        self.holidays = {date.fromisoformat(h) for h in holidays}

    def _windows(self, moment):
        """Working windows from the given moment onwards."""
        day = moment.date()
        while True:
            if day.weekday() < 5 and day not in self.holidays:
                begin = max(moment, datetime.combine(day, self.start))
                end = datetime.combine(day, self.end)
                if begin < end:
                    yield begin, end
            day += timedelta(days=1)

    def between(self, a, b):
        """Working time from a to b."""
        total = timedelta()
        for begin, end in self._windows(a):
            if begin >= b:
                return total
            total += min(end, b) - begin

    def add(self, moment, duration):
        """The moment when the given working time runs out."""
        for begin, end in self._windows(moment):
            if duration <= end - begin:
                return begin + duration
            duration -= end - begin
