"""蛇对蛇的棋盘感知。所有输入为框架裁好的 RGB 画面，输出仅含格坐标。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import cv2
import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

Point = tuple[int, int]
WIDTH: int = 29
HEIGHT: int = 25
DIRECTIONS: dict[str, Point] = {'w': (0, -1), 'a': (-1, 0), 's': (0, 1), 'd': (1, 0)}


@dataclass(frozen=True)
class Head:
    x: float
    y: float
    key: str

    @property
    def cell(self) -> Point:
        return round(self.x), round(self.y)


@dataclass
class Board:
    head: Head
    blocked: set[Point]
    body: set[Point]
    enemies: set[Point]
    beans: set[Point]
    items: set[Point]


def is_playing(score: NDArray[np.uint8]) -> bool:
    """检查 RGB 分数栏深蓝底和青色数码管，输出布尔值。"""
    sample = score[::4, ::4]
    ink = cv2.inRange(sample, (0, 138, 145), (112, 255, 255))
    dark = cv2.inRange(sample, (0, 0, 0), (55, 85, 95))
    return cv2.countNonZero(ink) > ink.size * 0.08 and cv2.countNonZero(dark) > dark.size * 0.4


def find_head(rgb: NDArray[np.uint8], last: Head | None = None) -> Head | None:
    """输入 RGB 棋盘，用成对白眼和鼻尖轮廓求连续格坐标及朝向。"""
    h, w = rgb.shape[:2]
    white = cv2.inRange(rgb, (216, 201, 194), (255, 255, 255))
    _, _, stats, centers = cv2.connectedComponentsWithStats(white)
    candidates = centers[(stats[:, 4] >= 9) & (stats[:, 4] <= 80) & (stats[:, 2:4].max(axis=1) <= 14)]
    best, result = 0.0, None
    if last is not None:
        # 双眼比飘字小。按与上一帧的距离排序，优先评估局部候选。
        diff = candidates - ((last.x+.5)*w/WIDTH,(last.y+.5)*h/HEIGHT)
        candidates = candidates[np.argsort(np.sum(diff**2,axis=1))]
    for n, eye in enumerate(candidates):
        remaining = candidates[n+1:]
        pairs = remaining[(abs(remaining-eye) <= 19).all(axis=1)]
        for other in pairs:
            ex, ey = abs(eye-other)
            if min(ex, ey) > 2.8 or not 9 <= max(ex, ey) <= 18.6:
                continue
            x, y = map(int, np.rint((eye + other) / 2))
            if not (5 <= x < w-5 and 5 <= y < h-5):
                continue
            # 眼睛比格中心靠前约四像素。短边的深色描边可区分正反方向，长边接蛇身。
            for key in ('w', 's') if ex > ey else ('a', 'd'):
                dx, dy = DIRECTIONS[key]
                patch = rgb if dx else rgb.transpose(1, 0, 2)
                a, b = (x, y) if dx else (y, x)
                line = patch[b-3:b+4, max(0,a-21):a+22].astype(np.int16)
                mid = min(21, a)
                if dx+dy < 0:
                    line = line[:, ::-1]
                    mid = line.shape[1]-1-mid
                back = line[:, max(0,mid-18):mid+5]
                red = ((back[:,:,0] > 168) & (back[:,:,0]-back[:,:,1] > 51) & (back[:,:,2] < 196)).mean()
                nose = line[:,mid+11:mid+19]
                edge = 1 if nose.shape[1] < 4 else (nose.mean(axis=2) < 105).mean(axis=0).max()
                xx, yy = (x-4*dx)*WIDTH/w-.5, (y-4*dy)*HEIGHT/h-.5
                distance = 0 if last is None else abs(xx-last.x)+abs(yy-last.y)
                if red < .48 and (last is None or distance > 2.1 or edge < .55):
                    continue
                value = 3*red+edge-min(1.0, distance*.15) + (.4 if last and last.key == key else 0)
                if value > best:
                    best, result = value, Head(xx, yy, key)
    return result


def _points(mask: NDArray[np.bool_]) -> set[Point]:
    rows, cols = np.nonzero(mask)
    return set(zip(cols.tolist(), rows.tolist(), strict=True))


def observe(rgb: NDArray[np.uint8], last: Head | None = None) -> Board | None:
    """将 RGB 棋盘分为蛇身、敌蛇、可收集物和障碍。未能辨认的实心格保守避让。"""
    head = find_head(rgb, last)
    if head is None:
        return None
    # 格线、光晕和蛇身描边会越界，只看格内。用每格多点占比容忍压缩失真和飘字。
    small = cv2.resize(rgb, (WIDTH*8, HEIGHT*8), interpolation=cv2.INTER_LINEAR)
    pixels = small.reshape(HEIGHT,8,WIDTH,8,3).transpose(0,2,1,3,4)[:,:,1:7,1:7].astype(np.int16)
    r,g,b = pixels.transpose(4,0,1,2,3)
    def ratio(mask: NDArray[np.bool_]) -> NDArray[np.float64]:
        return mask.mean(axis=(2,3))
    cyan = ratio((b-r > 65) & (g>140) & (abs(g-b)<52))
    own = ratio((r>187) & (g>28) & (r-g>52) & (b<188)) > .42
    gold = ratio((r>201) & (g>161) & (g-b>53)) > .23
    green = ratio((g>190) & (g-r>41) & (g-b>32)) > .26
    jewel = ratio((g>195) & (g-r>57) & (g-b>21)) > .10
    outline = ratio((r<90) & (g<130) & (b<143))
    mint = jewel & (outline>.045) & (ratio((r>155) & (g<180))<.10)
    # 二格道具的金色外框或绿色泡泡只占角落，不把邻近的整条蛇误当成道具。
    lime = ratio((g>203) & (g-r>57) & (g-b>42))
    bubble = (lime>.045) & (cyan>.26) & (outline<.04)
    stars = gold & (ratio((r>203) & (g>130) & (b<136))>.56)
    items = (green | mint | bubble | stars) & ~own
    beans = gold & ~items & ~own
    filled = (cyan<.68) & ~items & ~beans
    enemy = ratio(((b>130) & (g<126)) | ((r>183) & (g<31) & (b<100)) |
                  ((b>220) & (r>127) & (g>149) & (b-r>15)))>.38
    board = Board(head, _points(filled), _points(own), _points(enemy & filled & ~own),
                  _points(beans), _points(items))
    # 蛇头连续移动，前缘会占据前方格的近半部。只在远半部仍是空地时消除自身遮挡。
    dx,dy = DIRECTIONS[head.key]
    x,y = head.cell
    front = x+dx,y+dy
    phase = (head.x-x)*dx+(head.y-y)*dy
    if phase>.10 and front in board.blocked and front not in board.enemies:
        patch = pixels[y+dy,x+dx]
        if dy:
            patch = patch.transpose(1,0,2)
        far = patch[:, -3:] if dx+dy>0 else patch[:, :3]
        fr, fg, fb = far.transpose(2,0,1)
        if ((fb-fr>65) & (fg>140) & (abs(fg-fb)<52)).mean()>.83:
            board.blocked.discard(front)
            board.body.discard(front)
    board.blocked.add(head.cell)
    return board
