"""Fictional records constructed in memory. No network, credentials or corpus required."""

from datetime import timedelta

from guide.catalog import today


def venue(
    i="reeds",
    title="Museum of Reeds",
    name="芦苇馆",
    city="Amber Bay",
    area_zh="琥珀湾",
    xy=(30, 122),
    summary="music museum",
):
    return {
        "name": title,
        "id": i,
        "area": city,
        "area_zh": area_zh,
        "zh": name,
        "point": list(xy) if xy else None,
        "description": summary,
        "source": "https://example.org/places/" + i,
        "checked": str(today()),
    }


def record(
    i="reeds", topic="booking", text="Confirm the entry slot with the desk.", offset=12, source="desk"
):
    return {
        "place": i,
        "topic": topic,
        "text": text,
        "source": f"https://example.org/{source}/{topic}/{i}",
        "checked": str(today() - timedelta(days=3)),
        "until": str(today() + timedelta(days=offset)),
    }


def fictional():
    return {
        "guide": {
            "spec": {"type": "manual"},
            "places": [
                venue(),
                venue("grove", "Paper Garden", "纸艺园", xy=(30.2, 122), summary="garden and courtyard"),
                venue("pier", "Elm Pier", "榆木埠", xy=(30.001, 122), summary="river pier"),
                venue("road", "Ink Lane", "墨巷", xy=None, summary="old market street"),
                venue(
                    "otter", "Otter Hall", "水獭馆", "Blue Hollow", "蓝谷", (34, 109), "history museum"
                ),
                venue(
                    "brook",
                    "Glass Brook",
                    "玻璃溪",
                    "Blue Hollow",
                    "蓝谷",
                    (34.1, 109),
                    "water and gardens",
                ),
            ],
            "notes": [
                record(),
                record("reeds", "transport", "Get off at East Quay, then walk to the entrance."),
                record("pier", "return", "The boat leaves before sunset.", -1),
                record("pier", "food", "The pier cafe is on the second floor."),
                record("grove", "return", "Return from the east gate.", 5, "operator"),
                record("grove", "return", "Return from the west gate.", 5, "desk"),
                record("otter", "access", "Use the north lobby.", 0),
                record("road", "food", "Try the pear stall."),
            ],
        }
    }
