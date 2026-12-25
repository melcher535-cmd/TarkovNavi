"""Routenplanung: kurze Reihenfolge der Quest- und Story-Ziele auf einer Karte.

Jeder Punkt hat einen oder mehrere mögliche Orte (z. B. mehrere Fundorte desselben Gegenstands);
der Planer wählt den günstigsten. Ablauf:
1. Nearest-Neighbor liefert eine gültige Startroute,
2. bis 11 Punkte wird das exakte Optimum berechnet, darüber verkürzen 2-opt und Umsetzen
   einzelner Punkte die Route, ohne Abhängigkeiten zu verletzen,
3. dynamische Programmierung wählt zur festen Reihenfolge je Punkt den besten Ort.
Distanzen sind Meter (Luftlinie).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

Pos = tuple[float, float]
EXACT_POINTS, EXACT_SPOTS = 11, 16


@dataclass
class Point:
    id: str
    spots: list[Pos]
    after: set[str] = field(default_factory=set)  # IDs, die vorher erledigt sein müssen
    data: dict = field(default_factory=dict)


@dataclass
class Step:
    point: Point
    spot: int
    distance: float


@dataclass
class Route:
    steps: list[Step]
    unreachable: list[Point]
    end: int = -1             # Index des gewählten Extracts, -1 = keiner
    end_distance: float = 0.0

    @property
    def total(self) -> float:
        return sum(s.distance for s in self.steps) + self.end_distance


def dist(a: Pos, b: Pos) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _nearest(a: Pos, spots: list[Pos]) -> float:
    return min(dist(a, s) for s in spots)


def _construct(start: Pos, points: list[Point]) -> tuple[list[Point], list[Point]]:
    ids = {p.id for p in points}
    done: set[str] = set()
    rest, order, cur = list(points), [], start
    while rest:
        ready = [p for p in rest if not (p.after & ids) - done]
        if not ready:
            break  # zyklische Abhängigkeit
        nxt = min(ready, key=lambda p: (_nearest(cur, p.spots), p.id))
        cur = min(nxt.spots, key=lambda s: dist(cur, s))
        order.append(nxt)
        done.add(nxt.id)
        rest.remove(nxt)
    return order, rest


def _assign(start: Pos, order: list[Point], ends: list[Pos]) -> tuple[float, list[int], int]:
    """Beste Ortswahl zur festen Reihenfolge: (Gesamtlänge, Ort je Punkt, Extract)."""
    cost, prev, back = [0.0], [start], []
    layers = [p.spots for p in order] + ([ends] if ends else [])
    for spots in layers:
        row, frm = [], []
        for s in spots:
            j = min(range(len(prev)), key=lambda k: cost[k] + dist(prev[k], s))
            row.append(cost[j] + dist(prev[j], s))
            frm.append(j)
        back.append(frm)
        cost, prev = row, spots
    i = min(range(len(cost)), key=cost.__getitem__)
    total, pick = cost[i], []
    for frm in reversed(back):
        pick.append(i)
        i = frm[i]
    pick.reverse()
    return total, pick[:len(order)], pick[-1] if ends else -1


def _valid(order: list[Point], ids: set[str]) -> bool:
    done: set[str] = set()
    for p in order:
        if (p.after & ids) - done:
            return False
        done.add(p.id)
    return True


def _improve(start: Pos, order: list[Point], ends: list[Pos], budget: float) -> list[Point]:
    ids, deadline = {p.id for p in order}, time.monotonic() + budget
    constrained = any(p.after & ids for p in order)
    best, best_cost = order, _assign(start, order, ends)[0]
    improved = True
    while improved:
        improved = False
        n = len(best)
        candidates = [("rev", i, j) for i in range(n - 1) for j in range(i + 1, n)]
        candidates += [("mov", i, j) for i in range(n) for j in range(n) if j not in (i, i - 1)]
        for kind, i, j in candidates:
            if time.monotonic() > deadline:
                return best
            if kind == "rev":
                cand = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
            else:
                cand = best[:i] + best[i + 1:]
                cand.insert(j, best[i])
            if constrained and not _valid(cand, ids):
                continue
            c = _assign(start, cand, ends)[0]
            if c < best_cost - 1e-6:
                best, best_cost, improved = cand, c, True
    return best


def _exact(start: Pos, points: list[Point], ends: list[Pos]) -> list[Point]:
    """Held-Karp: beweisbar kürzeste gültige Reihenfolge für kleine Routen."""
    idx = {p.id: i for i, p in enumerate(points)}
    need = [sum(1 << idx[a] for a in p.after if a in idx) for p in points]
    full = (1 << len(points)) - 1
    layer = {(0, -1, 0): (0.0, None)}
    history = [layer]
    for _ in points:
        nxt: dict = {}
        for state, (cost, _p) in layer.items():
            mask, last, spot = state
            cur = start if last < 0 else points[last].spots[spot]
            for i, p in enumerate(points):
                if mask >> i & 1 or need[i] & ~mask:
                    continue
                for k, s in enumerate(p.spots):
                    key, c = (mask | 1 << i, i, k), cost + dist(cur, s)
                    if key not in nxt or c < nxt[key][0] - 1e-9:
                        nxt[key] = (c, state)
        layer = nxt
        history.append(layer)

    def finish(state):
        s = points[state[1]].spots[state[2]]
        return layer[state][0] + (_nearest(s, ends) if ends else 0.0)

    state = min((s for s in layer if s[0] == full), key=finish)
    order = []
    for lay in reversed(history[1:]):
        order.append(points[state[1]])
        state = lay[state][1]
    return order[::-1]


def plan(start: Pos, points: list[Point], ends: list[Pos] | None = None, budget: float = 1.5) -> Route:
    ends = list(ends or [])
    points = [p for p in points if p.spots]
    if len({p.id for p in points}) != len(points):
        raise ValueError("Doppelte Punkt-IDs")
    order, unreachable = _construct(start, points)
    if 1 < len(order) <= EXACT_POINTS and sum(len(p.spots) for p in order) <= EXACT_SPOTS:
        order = _exact(start, order, ends)
    else:
        order = _improve(start, order, ends, budget)
    _, pick, end = _assign(start, order, ends)
    steps, cur = [], start
    for p, k in zip(order, pick):
        steps.append(Step(p, k, dist(cur, p.spots[k])))
        cur = p.spots[k]
    return Route(steps, unreachable, end, dist(cur, ends[end]) if end >= 0 else 0.0)
