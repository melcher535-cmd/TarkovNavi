"""Fahrplan: alle noch fehlenden Quests bis zu einem Ziel, nach Abhängigkeiten in Spalten geordnet."""
from __future__ import annotations


def build(tasks: dict[str, dict], goals: list[str], done: set[str]) -> tuple[list[list[str]], list[tuple[str, str]], dict[str, int]]:
    """(Spalten mit Quest-IDs, Kanten Voraussetzung -> Quest, Anzahl dadurch freigeschalteter Quests)."""
    need: set[str] = set()
    stack = [g for g in goals if g in tasks and g not in done]
    while stack:
        i = stack.pop()
        if i not in need:
            need.add(i)
            stack += [r for r in tasks[i]["requires"] if r in tasks and r not in done]
    depth: dict[str, int] = {}

    def level(i, path=()):
        if i in depth:
            return depth[i]
        if i in path:
            return 0  # fehlerhafte Daten: Kreis
        reqs = [r for r in tasks[i]["requires"] if r in need]
        depth[i] = 1 + max((level(r, (*path, i)) for r in reqs), default=-1)
        return depth[i]
    for i in sorted(need):
        level(i)
    columns: list[list[str]] = [[] for _ in range(max(depth.values(), default=-1) + 1)]
    for i in sorted(need):
        columns[depth[i]].append(i)
    edges = [(r, i) for i in sorted(need) for r in tasks[i]["requires"] if r in need]
    after: dict[str, set[str]] = {i: set() for i in need}
    for col in reversed(columns):
        for i in col:
            for r in tasks[i]["requires"]:
                if r in need:
                    after[r] |= after[i] | {i}
    # Spalten so sortieren, dass Linien möglichst wenig kreuzen
    pos: dict[str, float] = {}
    for col in columns:
        col.sort(key=lambda i: (sum(pos.get(r, 0) for r in tasks[i]["requires"] if r in pos) / max(1, sum(r in pos for r in tasks[i]["requires"])), i))
        pos.update({i: k / max(1, len(col)) for k, i in enumerate(col)})
    return columns, edges, {i: len(v) for i, v in after.items()}


def window(frm: int, until: int, clocks: list[int]) -> tuple[bool, int, int]:
    """Zeitfenster (Ingame-Stunden) gegen die Ingame-Uhren (Sekunden):
    (jetzt offen, echte Minuten bis Öffnung/Schluss, Nummer der passenden Uhr)."""
    def inside(h):
        return frm <= h < until if frm < until else h >= frm or h < until
    waits = []
    for n, c in enumerate(clocks):
        if inside(c / 3600):
            left = (until * 3600 - c) % 86400
            return True, max(1, round(left / 7 / 60)), n
        waits.append(((frm * 3600 - c) % 86400, n))
    return False, max(1, round(min(waits)[0] / 7 / 60)), min(waits)[1]
