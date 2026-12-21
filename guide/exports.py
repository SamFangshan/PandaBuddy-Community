"""Use one verified payload for phone images, PDFs and editable documents."""

from .catalog import clean
from .planner import checked_days, describe


def prepare(items, data):
    days = checked_days(data["days"], items)
    timed = data["mode"] == "timed"
    zh = data.get("zh") is True
    title = describe(days, items, zh)
    rows, refs, credits = [], {}, {}
    for number, day in enumerate(days, 1):
        label = f"第 {number} 天" if zh else f"Day {number}"
        heading = day["date"] or title
        rows.append(["day", "", label + " · " + heading])
        if not day["stops"]:
            rows.append(["body", "", "自由活动" if zh else "Open day"])
        for stop in day["stops"]:
            p = items[stop["id"]]
            names = [p["name"], p["zh"]]
            name = "  /  ".join(dict.fromkeys(filter(None, reversed(names) if zh else names)))
            rows.append(["slot" if timed else "body", "≈" + stop["time"] if timed else "", name])
            refs[p["source"]] = (name, p["checked"])
            if credit := p.get("credit"):
                credits[credit["url"]] = credit["text"]
            shown = set()
            for n in p["notes"]:
                if day["date"] and day["date"] > n["until"]:
                    continue
                if n["topic"] not in shown:
                    rows.append(["body", "", (n["zh"] if zh else "") or n["text"]])
                    shown.add(n["topic"])
                refs[n["source"]] = (name, n["checked"])
        notes = data.get("notes", {}).get(str(number - 1), "")
        if notes:
            rows.append(["body", "", ("备注 · " if zh else "My note · ") + clean(notes, 320)])
    if sum(len(line) for _, _, line in rows) > 22000 or len(refs) > 120:
        raise ValueError("Export a shorter route")
    footer = (
        "≈ 为估算。出发前请向运营方确认预约、开放和返程安排，在地图上核对各段路线。"
        if zh
        else "≈ marks an estimate. Check admission and the last return with the operator. "
        "Verify each leg in a route planner before you go."
    )
    links = [
        [name, url, ("查阅于 " if zh else "Checked ") + checked] for url, (name, checked) in refs.items()
    ]
    links.extend([label, url, "许可" if zh else "License"] for url, label in credits.items())
    return {
        "title": title,
        "zh": zh,
        "rows": rows,
        "links": links,
        "heading": "参考资料" if zh else "References",
        "footer": footer,
    }
