"""Reorder a short, user-selected route while keeping any fixed endpoints."""

import math


def arc_km(first, second):
    """Great-circle distance between (latitude, longitude) pairs in radians."""
    x, y = first
    u, v = second
    return 12742 * math.asin(
        math.sqrt(
            min(1, math.sin((u - x) / 2) ** 2 + math.cos(x) * math.cos(u) * math.sin((v - y) / 2) ** 2)
        )
    )


def optimize(stops, distance, start=None, end=None):
    path = list(dict.fromkeys(stops))
    if start in path:
        path.remove(start)
        path.insert(0, start)
    if end in path:
        path.remove(end)
        path.append(end)
    # Reverse subsequences only when doing so reduces distance, preserving fixed ends.
    for _ in range(len(path)):
        best = path
        score = distance(path)
        for i in range(int(bool(start)), len(path) - 1):
            for j in range(i + 2, len(path) + 1 - int(bool(end))):
                trial = path[:i] + path[i:j][::-1] + path[j:]
                d = distance(trial)
                if d < score - 0.01:
                    score, best = d, trial
        if best == path:
            break
        path = best
    return path
