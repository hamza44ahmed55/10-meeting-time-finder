"""The lines a person reads: one meeting, every zone, and the warnings.

Two rules run through it. A clock reading never appears without its zone, and a
day that is not 24 hours long says so, because that is the day a call gets missed.
"""

from __future__ import annotations

from meeting_time.meeting import Meeting, ZoneView, views as build_views
from meeting_time import zones as z

LABELS = {
    "ar": {
        "meeting": "الاجتماع", "utc": "بتوقيت UTC", "length": "المدة",
        "minutes": "دقيقة", "zone": "المكان", "local": "الساعة عندهم",
        "day": "اليوم", "offset": "فرق التوقيت", "daylen": "طول اليوم",
        "hours": "ساعة", "same": "نفس اليوم", "yesterday": "قبل بيوم",
        "tomorrow": "بعد يوم", "work": "جوه ساعات العمل", "outside": "بره ساعات العمل",
        "forward": "الساعة بتتقدم", "back": "الساعة بتتأخر",
        "warn": "تحذير", "assumed": "الساعة دي بتحصل مرتين، خدنا الأولى.",
        "short_day": "اليوم ده مش 24 ساعة: طوله",
        "found": "أقرب مواعيد تنفع الكل", "none": "مفيش وقت ينفع الكل في المدة دي.",
        "slot": "الاقتراح",
    },
    "en": {
        "meeting": "Meeting", "utc": "in UTC", "length": "Length",
        "minutes": "minutes", "zone": "Zone", "local": "Their clock",
        "day": "Day", "offset": "Offset", "daylen": "Day length",
        "hours": "hours", "same": "same day", "yesterday": "yesterday",
        "tomorrow": "tomorrow", "work": "inside work hours", "outside": "outside work hours",
        "forward": "clocks go forward", "back": "clocks go back",
        "warn": "warning", "assumed": "that clock reading happens twice; the first one was taken.",
        "short_day": "that local day is not 24 hours: it is",
        "found": "Earliest times that work for everyone", "none": "No time fits every window in that range.",
        "slot": "Slot",
    },
}


def label(lang: str, key: str) -> str:
    return LABELS.get(lang, LABELS["en"]).get(key, key)


def table(headers, rows) -> str:
    widths = [len(head) for head in headers]
    for row in rows:
        for index, cell in enumerate(row):
            if index < len(widths):
                widths[index] = max(widths[index], len(cell))
    lines = ["  ".join(head.ljust(widths[i]) for i, head in enumerate(headers)).rstrip()]
    lines.append("  ".join("-" * width for width in widths).rstrip())
    for row in rows:
        lines.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
    return "\n".join(lines)


def day_word(view: ZoneView, lang: str) -> str:
    if view.day_delta == 0:
        return label(lang, "same")
    if view.day_delta == -1:
        return label(lang, "yesterday")
    if view.day_delta == 1:
        return label(lang, "tomorrow")
    return f"{view.day_delta:+d}"


def warnings_for(view: ZoneView, lang: str) -> list[str]:
    """Everything about this zone a person would be annoyed to find out late."""
    out: list[str] = []
    change = view.transition
    if change:
        direction = label(lang, "forward") if change.forward else label(lang, "back")
        minutes = int(change.shift.total_seconds() // 60)
        out.append(f"{label(lang, 'warn')}: {direction} {minutes} {label(lang, 'minutes')}"
                   f" ({change.local_before:%H:%M} -> {change.local_after:%H:%M})")
    if abs(view.day_hours - 24) > 0.01:
        out.append(f"{label(lang, 'short_day')} {view.day_hours:g} {label(lang, 'hours')}")
    return out


def show_text(meeting: Meeting, seen: list[ZoneView], lang: str = "en") -> str:
    """The whole picture: when it is, where, and what changes that day."""
    lines = [
        f"{label(lang, 'meeting')}: {meeting.instant:%Y-%m-%d %H:%M} {label(lang, 'utc')}"
        f"   {label(lang, 'length')}: {meeting.duration_minutes} {label(lang, 'minutes')}",
    ]
    if meeting.assumption == "ambiguous":
        lines.append(label(lang, "assumed"))
    rows = []
    for view in seen:
        work = ""
        if view.in_work_hours is not None:
            work = label(lang, "work") if view.in_work_hours else label(lang, "outside")
        rows.append([view.zone, view.local.strftime("%Y-%m-%d %H:%M"), day_word(view, lang),
                     f"{z.clock(view.offset)} {view.label}", f"{view.day_hours:g}", work])
    lines += ["", table([label(lang, "zone"), label(lang, "local"), label(lang, "day"),
                         label(lang, "offset"), label(lang, "daylen"), ""], rows)]
    notes = [f"{view.zone}: {note}" for view in seen for note in warnings_for(view, lang)]
    if notes:
        lines += [""] + notes
    return "\n".join(lines)


def find_text(slots: list[Meeting], windows, lang: str = "en") -> str:
    """The suggested times, each one shown in every zone that has to attend."""
    if not slots:
        return label(lang, "none")
    blocks = []
    for number, slot in enumerate(slots, start=1):
        seen = build_views(slot, [window.zone for window in windows],
                           {window.zone: (window.start_hour, window.end_hour) for window in windows})
        rows = [[view.zone, view.local.strftime("%Y-%m-%d %H:%M"), day_word(view, lang),
                 f"{z.clock(view.offset)} {view.label}"] for view in seen]
        blocks.append(f"{label(lang, 'slot')} {number}: {slot.instant:%Y-%m-%d %H:%M} UTC\n"
                      + table([label(lang, "zone"), label(lang, "local"), label(lang, "day"),
                               label(lang, "offset")], rows))
    return "\n\n".join(blocks)
