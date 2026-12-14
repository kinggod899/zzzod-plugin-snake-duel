"""棋盘决策只依赖识别结果，回放和实机共用。"""
from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from snake_duel.vision import DIRECTIONS, HEIGHT, WIDTH

if TYPE_CHECKING:
    from snake_duel.vision import Board, Head, Point

MODES: tuple[str, ...] = ('综合收集', '道具优先', '魔豆优先', '成长冲分', '身体拦截', '外圈生存', '撞边界', '被敌方拦截')


def step(p: Point, d: Point) -> Point:
    return p[0]+d[0], p[1]+d[1]


def inside(p: Point) -> bool:
    return 0 <= p[0] < WIDTH and 0 <= p[1] < HEIGHT


ADJ: dict[Point, list[Point]] = {
    (x,y): [step((x,y),d) for d in DIRECTIONS.values() if inside(step((x,y),d))]
    for y in range(HEIGHT) for x in range(WIDTH)
}


def risk_cells(enemies: set[Point]) -> set[Point]:
    """敌蛇两端都可能向前一格。找不到头尾时不赌哪端会退。"""
    return {q for p in enemies if len(enemies.intersection(ADJ[p])) <= 1 for q in ADJ[p]}


def _route(start: Point, walls: set[Point], goals: dict[Point, int], need: int) -> float:
    """同一次广搜计算食物最短路和逃生空间。空间足够且更远目标无法胜出时结束。"""
    seen = {start}
    queue = deque([(start,0)])
    best = -60
    upper = max(goals.values(), default=-60)
    while queue:
        p, dist = queue.popleft()
        if p in goals:
            best = max(best, goals[p]-dist)
        if len(seen)>=need and upper-dist<=best:
            break
        for q in ADJ[p]:
            if q not in walls and q not in seen:
                seen.add(q)
                queue.append((q,dist+1))
    return best - 100*max(0, need-len(seen))/need


def choose(board: Board, mode: str) -> str:
    head = board.head
    pos = head.cell
    delta = DIRECTIONS[head.key]
    behind = step(pos,(-delta[0],-delta[1]))
    if mode == '撞边界':
        return head.key
    danger = risk_cells(board.enemies)
    walls = board.blocked | {pos,behind}
    chase = mode == '被敌方拦截' and bool(board.enemies)
    if chase:
        walls -= board.enemies
        danger.clear()
        goals = dict.fromkeys(board.enemies, 20)
    else:
        goals = dict.fromkeys(board.beans, 0)
        goals.update(dict.fromkeys(board.items, {'道具优先': 36,'魔豆优先': -15, '成长冲分': 2}.get(mode,7)))
        if mode == '身体拦截':
            # 从端点向外延长三格，让蛇身提前横过可能的路线，仍避开敌蛇下一格。
            for p in board.enemies:
                links = board.enemies.intersection(ADJ[p])
                if len(links) == 1:
                    link = links.pop()
                    aim = (4*p[0]-3*link[0],4*p[1]-3*link[1])
                    if inside(aim) and aim not in walls and aim not in danger:
                        goals[aim] = 9
    # 长蛇沿外圈行进可将敌蛇留在内部，保留身体拦截机会。只在出口畅通时绕行。
    ring = mode == '外圈生存' or (mode == '成长冲分' and len(board.body)>=70)
    if ring:
        goals = {p: 0 for p in ADJ if len(ADJ[p]) < 4}
    best, answer = -1000.0, head.key
    for key, direction in DIRECTIONS.items():
        dest = step(pos,direction)
        if dest == behind or not inside(dest) or dest in walls:
            continue
        safe = walls | danger
        score = _route(dest, safe, goals, min(90, max(14, len(board.body)+4)))
        if dest in danger:
            score -= 95
        if not chase and not any(p not in walls for p in ADJ[dest]):
            score -= 220
        if key == head.key:
            score += .48
        if not ring and not chase and len(ADJ[dest]) < 4:
            score -= .5
        if score > best:
            best, answer = score, key
    return answer


class Pilot:
    """每局独立跟踪。只在蛇头接近格中心时转弯，等待画面反映上次输入。"""

    def __init__(self, mode: str) -> None:
        self.mode: str = mode
        self.last: Head | None = None
        self.last_input: float = -1
        self.last_turn: Point | None = None
        self.start: Point | None = None
        self.moving: bool = False
        self.turns: int = 0
        self.length: int = 0

    def update(self, board: Board, now: float) -> str | None:
        head = board.head
        self.last = head
        self.length = max(self.length, len(board.body))
        if self.start is None:
            self.start = head.cell
        if head.cell != self.start:
            self.moving = True
        if not self.moving:
            if now-self.last_input > .35:
                self.last_input = now
                return head.key
            return None
        dx,dy = DIRECTIONS[head.key]
        x,y = head.cell
        phase = (head.x-x)*dx+(head.y-y)*dy
        if phase < -.49 or (now-self.last_input < .075 and self.last_turn is not None):
            return None
        if self.last_turn == head.cell and now-self.last_input < .19:
            return None
        key = choose(board,self.mode)
        if key != head.key:
            self.last_input = now
            self.last_turn = head.cell
            self.turns += 1
            return key
        return None
