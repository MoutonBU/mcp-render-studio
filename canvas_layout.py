"""Deterministic workflow lanes. Only card positions change."""
from collections import deque
from math import ceil, sqrt
from PySide6.QtCore import QPointF


def arrange(cards, wires, fixed=()):
    if not cards:
        return {}
    cards = sorted(cards,key=lambda n:(n.y(),n.x()))
    parents = {n:[] for n in cards}
    children = {n:[] for n in cards}
    for wire in wires:
        a,b = wire.src,wire.dst
        if a in parents and b in parents:
            parents[b].append(a)
            children[a].append(b)
    # Each connected workflow gets its own horizontal band.
    seen,lanes,loose = set(),[],[]
    for root in cards:
        if root in seen:
            continue
        todo = [root]
        seen.add(root)
        lane = []
        while todo:
            node = todo.pop()
            lane.append(node)
            for other in parents[node]+children[node]:
                if other not in seen:
                    todo.append(other)
                    seen.add(other)
        if len(lane)==1:
            loose.append(root)
        else:
            lanes.append(lane)

    def grid(n):
        return ceil(n/28)*28

    x0 = grid(min(n.x() for n in cards))
    top = grid(min(n.y() for n in cards))
    positions = {}
    for lane in lanes:
        remaining = {n:len(parents[n]) for n in lane}
        ready = deque(n for n in lane if not remaining[n])
        level = dict.fromkeys(lane,0)
        columns = {}
        while remaining:
            if not ready:  # break a cycle for layout only
                ready.append(min(remaining,key=remaining.get))
            n = ready.popleft()
            del remaining[n]
            columns.setdefault(level[n],[]).append(n)
            for child in children[n]:
                if child in remaining:
                    level[child] = max(level[child],level[n]+1)
                    remaining[child] -= 1
                    if not remaining[child]:
                        ready.append(child)
        heights = {k:sum(grid(n.h+84) for n in col) for k,col in columns.items()}
        band = max(heights.values())
        x = x0
        def order(n):
            incoming = [positions[p].y()+p.h/2 for p in parents[n] if p in positions]
            return (sum(incoming)/len(incoming) if incoming else n.y(),n.y())
        for k in sorted(columns):
            y = top+grid((band-heights[k])/2)
            for n in sorted(columns[k],key=order):
                positions[n] = QPointF(x,y)
                y += grid(n.h+84)
            x += grid(max(n.w for n in columns[k])+168)
        top += band+84
    count = max(1,ceil(sqrt(len(loose))))
    for i in range(0,len(loose),count):
        row = loose[i:i+count]
        x = x0
        for n in row:
            positions[n] = QPointF(x,top)
            x += grid(n.w+112)
        top += grid(max(n.h for n in row)+84)

    # Shift the whole selection together past stationary cards, keeping its shape.
    blocked = []
    for n,pos in positions.items():
        for other in fixed:
            if pos.x()<other.x()+other.w+56 and pos.x()+n.w+56>other.x():
                blocked.append((other.y()-pos.y()-n.h-56,other.y()+other.h+56-pos.y()))
    shift = 0
    for low,high in sorted(blocked):
        if low<shift<high:
            shift = grid(high)
    return {n:p+QPointF(0,shift) for n,p in positions.items()}
