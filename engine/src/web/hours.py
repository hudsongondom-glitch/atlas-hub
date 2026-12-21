"""Opening hours: read them from the setup form and write them as a sentence for the FAQ."""
import re

from web.store import DAYS

TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def from_form(form):
    """{"Monday": ["08:00", "17:00"], ...} from the boxes open_Monday, close_Monday and closed_Monday. Closed days are left out."""
    hours, problems = {}, []
    for day in DAYS:
        if form.get(f"closed_{day}"):
            continue
        opens, closes = (form.get(f"open_{day}") or "").strip(), (form.get(f"close_{day}") or "").strip()
        if not opens and not closes:
            continue
        if not (TIME.match(opens) and TIME.match(closes)):
            problems.append(f"{day}: write both times like 08:00 and 17:00, or tick Closed.")
        elif opens >= closes:
            problems.append(f"{day}: the closing time must be later than the opening time.")
        else:
            hours[day] = [opens, closes]
    return hours, problems


def friendly(time):
    """'08:00' -> '8am', '13:30' -> '1:30pm'."""
    hour, minute = int(time[:2]), time[3:]
    suffix = "am" if hour < 12 else "pm"
    hour = hour % 12 or 12
    return f"{hour}{'' if minute == '00' else ':' + minute}{suffix}"


def as_text(hours):
    """'Monday to Friday 8am to 5pm, Saturday 8am to 1pm, closed on Sunday.' Days with the same times are joined."""
    if not hours:
        return ""
    groups = []   # [first day, last day, times]
    for day in DAYS:
        times = hours.get(day)
        if groups and groups[-1][2] == times and DAYS.index(groups[-1][1]) == DAYS.index(day) - 1:
            groups[-1][1] = day
        else:
            groups.append([day, day, times])
    parts, closed = [], []
    for first, last, times in groups:
        days = first if first == last else f"{first} to {last}"
        if times:
            parts.append(f"{days} {friendly(times[0])} to {friendly(times[1])}")
        else:
            closed.append(days)
    text = ", ".join(parts)
    if closed:
        text += ", closed on " + " and ".join(closed)
    return text + "."
