from __future__ import annotations

from typing import TYPE_CHECKING

from one_dragon.base.operation.application.application_factory import ApplicationFactory
from snake_duel import const
from snake_duel.app import SnakeApp
from snake_duel.config import SnakeConfig

if TYPE_CHECKING:
    from zzz_od.context.zzz_context import ZContext


class SnakeFactory(ApplicationFactory):
    def __init__(self, ctx: ZContext) -> None:
        super().__init__(const)
        self.ctx: ZContext = ctx

    def create_config(self, instance_idx: int, group_id: str) -> SnakeConfig:
        return SnakeConfig(const.APP_ID, instance_idx, group_id)

    def create_application(self, instance_idx: int, group_id: str) -> SnakeApp:
        return SnakeApp(self.ctx, self.get_config(instance_idx, group_id))
