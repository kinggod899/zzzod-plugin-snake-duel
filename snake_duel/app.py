from __future__ import annotations

import re
from typing import TYPE_CHECKING

from one_dragon.base.operation.operation_edge import node_from
from one_dragon.base.operation.operation_node import operation_node
from one_dragon.utils.log_utils import log
from snake_duel import const
from snake_duel.const import MENU, PLAY, RESULT
from snake_duel.round_op import SnakeRound
from zzz_od.application.zzz_application import ZApplication
from zzz_od.operation.arcade.arcade_start_game import ArcadeStartGame
from zzz_od.operation.back_to_normal_world import BackToNormalWorld

if TYPE_CHECKING:
    from one_dragon.base.operation.operation_round_result import OperationRoundResult
    from snake_duel.config import SnakeConfig
    from zzz_od.context.zzz_context import ZContext


class SnakeApp(ZApplication):
    def __init__(self, ctx: ZContext, config: SnakeConfig) -> None:
        super().__init__(ctx, app_id=const.APP_ID, op_name=const.APP_NAME)
        self.config: SnakeConfig = config
        self.done: int = 0
        self.from_world: bool = False

    @operation_node(name='确认入口', is_start_node=True)
    def entry(self) -> OperationRoundResult:
        self.done = 0
        screen = self.check_and_update_current_screen(self.last_screenshot, screen_name_list=[RESULT, PLAY, MENU, '大世界-普通'])
        self.from_world = screen == '大世界-普通'
        if screen not in (RESULT, PLAY, MENU, '大世界-普通'):
            return self.round_fail('请进入蛇对蛇单人开始页、对局或结算页', wait=0)
        return self.round_success(screen, wait=0)

    @node_from(from_name='确认入口', status='大世界-普通')
    @operation_node(name='前往电玩店', screenshot_before_round=False)
    def travel(self) -> OperationRoundResult:
        return self.round_by_op_result(ArcadeStartGame(self.ctx, '蛇对蛇').execute(), wait=.5)

    @node_from(from_name='确认入口', status=MENU)
    @operation_node(name='开始游戏', timeout_seconds=14)
    def start(self) -> OperationRoundResult:
        if not self.ctx.controller.game_win.is_win_active:
            return self.round_fail('游戏已失去焦点',wait=0)
        if self.node_clicked:
            return self._wait_board()
        return self.round_by_find_and_click_area(self.last_screenshot, MENU, '开始游戏', pre_delay=0,
            success_wait=.45,retry_wait=.25,until_find_all=[(PLAY,'加速'),(PLAY,'返回')])

    @node_from(from_name='确认入口', status=RESULT)
    @node_from(from_name='挑战', status='继续')
    @operation_node(name='再次挑战', timeout_seconds=14)
    def retry_game(self) -> OperationRoundResult:
        if self.node_clicked:
            return self._wait_board()
        if self.check_and_update_current_screen(self.last_screenshot,screen_name_list=[RESULT]) != RESULT:
            return self.round_retry('等待结算',wait=.2)
        if not self.ctx.run_context.is_context_running or not self.ctx.controller.game_win.is_win_active:
            return self.round_fail('游戏已失去焦点或运行已中止',wait=0)
        # 结算页右下角仅提示快捷键，鼠标点击无效。按过一次后只等棋盘，防止误开加速。
        self.ctx.controller.keyboard_controller.press('j', press_time=.09)
        self.node_clicked = True
        return self.round_wait('已按 J',wait=.45)

    def _wait_board(self) -> OperationRoundResult:
        if not self.ctx.controller.game_win.is_win_active:
            return self.round_fail('游戏已失去焦点',wait=0)
        if self.check_and_update_current_screen(self.last_screenshot,screen_name_list=[PLAY]) == PLAY:
            return self.round_success(wait=0)
        return self.round_retry('等待新棋盘，请确认一条龙与游戏权限一致',wait=.25)

    @node_from(from_name='确认入口', status=PLAY)
    @node_from(from_name='前往电玩店')
    @node_from(from_name='开始游戏')
    @node_from(from_name='再次挑战')
    @operation_node(name='挑战', screenshot_before_round=False)
    def run_game(self) -> OperationRoundResult:
        log.info(f'蛇对蛇 {self.config.mode} 第 {self.done+1}/{self.config.games} 局')
        op = SnakeRound(self.ctx, self.config.mode, self.config.boost_seconds)
        try:
            outcome = op.execute()
        finally:
            op.release()
        if not outcome.success:
            return self.round_fail(outcome.status,wait=0)
        self.done += 1
        scores = re.findall(r'[0-9]+',str(outcome.data).replace(',', ''))
        reached = self.config.target_score > 0 and len(scores)==1 and int(scores[0]) >= self.config.target_score
        if reached:
            log.info(f'蛇对蛇 已达到目标分数 {self.config.target_score}')
        if self.config.restart and self.done < self.config.games and not reached:
            return self.round_success('继续',wait=.3)
        return self.round_success('返回大世界' if self.from_world else '完成', wait=0)

    @node_from(from_name='挑战', status='返回大世界')
    @operation_node(name='返回大世界', screenshot_before_round=False)
    def home(self) -> OperationRoundResult:
        return self.round_by_op_result(BackToNormalWorld(self.ctx).execute(),wait=.2)
