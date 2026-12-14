from __future__ import annotations

import time
from typing import TYPE_CHECKING

from one_dragon.base.operation.operation_edge import node_from
from one_dragon.base.operation.operation_node import operation_node
from one_dragon.utils.cv2_utils import crop_image_only
from one_dragon.utils.log_utils import log
from snake_duel.const import PLAY, RESULT
from snake_duel.planner import Pilot
from snake_duel.vision import is_playing, observe
from zzz_od.operation.zzz_operation import ZOperation

if TYPE_CHECKING:
    from one_dragon.base.operation.operation_base import OperationResult
    from one_dragon.base.operation.operation_round_result import OperationRoundResult
    from zzz_od.context.zzz_context import ZContext


class SnakeRound(ZOperation):
    def __init__(self, ctx: ZContext, mode: str, boost_seconds: int = 0) -> None:
        super().__init__(ctx, op_name='蛇对蛇单局', need_check_game_win=False)
        self.pilot: Pilot = Pilot(mode)
        self.boosting: bool = False
        self.boost_seconds: int = boost_seconds
        self.boost_start: float | None = None
        self.seen: float = 0
        self.started: float = 0
        self.frames: int = 0
        self.found: int = 0

    def release(self) -> None:
        if self.boosting:
            self.ctx.controller.keyboard_controller.release('j')
            self.boosting = False
            self.boost_start = None

    def handle_pause(self) -> None:
        self.release()
        super().handle_pause()

    def after_operation_done(self, result: OperationResult) -> None:
        self.release()
        super().after_operation_done(result)

    @operation_node(name='确认棋盘', is_start_node=True, timeout_seconds=12)
    def check(self) -> OperationRoundResult:
        if self.check_and_update_current_screen(self.last_screenshot, screen_name_list=[PLAY]) != PLAY:
            return self.round_retry('等待单人棋盘', wait=.25)
        self.started = self.seen = time.monotonic()
        return self.round_success(wait=0)

    @node_from(from_name='确认棋盘')
    @operation_node(name='控制蛇头', mute=True, timeout_seconds=1200)
    def play(self) -> OperationRoundResult:
        controller = self.ctx.controller
        if not controller.game_win.is_win_active:
            self.release()
            return self.round_fail('游戏已失去焦点', wait=0)
        area = self.ctx.screen_loader.get_area
        now = time.monotonic()
        score = crop_image_only(self.last_screenshot, area(PLAY, '计分板').rect)
        if not is_playing(score):
            self.release()
            if self.check_and_update_current_screen(self.last_screenshot, screen_name_list=[RESULT]) == RESULT:
                text = self.ctx.ocr.run_ocr_single_line(crop_image_only(self.last_screenshot, area(RESULT,'本次分数').rect))
                log.info(f'蛇对蛇 {text}，运行 {now-self.started:.1f} 秒，转向 {self.pilot.turns} 次，识别 {self.found}/{self.frames} 帧')
                return self.round_success('已结算', data=text, wait=.25)
            if now-self.seen > 10:
                return self.round_fail('未确认结算', wait=0)
            return self.round_wait(wait=.15)
        self.frames += 1
        board = observe(crop_image_only(self.last_screenshot, area(PLAY, '棋盘').rect), self.pilot.last)
        if board is None:
            if now-self.seen > .28:
                self.release()
            if now-self.seen > 14:
                return self.round_fail('长时间无法定位蛇头', wait=0)
            return self.round_wait(wait=.005)
        self.seen = now
        self.found += 1
        key = self.pilot.update(board,now)
        if not self.ctx.run_context.is_context_running or not controller.game_win.is_win_active:
            self.release()
            return self.round_wait(wait=.03)
        # 单人街机只提供按键转向和长按加速，方向键点按后由游戏保持航向。
        if key:
            log.debug(f'蛇对蛇 {now-self.started:.2f}s ({board.head.x:.2f},{board.head.y:.2f}) {board.head.key}→{key} 豆{len(board.beans)} 道具{len(board.items)}')
            controller.keyboard_controller.press(key,press_time=.025)
        if not self.pilot.moving and now-self.started > 8:
            return self.round_fail('未检测到移动，请检查按键和窗口权限',wait=0)
        if self.boost_start is not None and now-self.boost_start >= self.boost_seconds + 1:
            self.release()
            self.boost_seconds = 0
        if self.pilot.moving and self.boost_seconds and not self.boosting:
            if self.ctx.run_context.is_context_running and controller.game_win.is_win_active:
                self.boosting = True
                self.boost_start = now
                controller.keyboard_controller.press('j')
        return self.round_wait(wait=.003)
