from __future__ import annotations

from typing import TYPE_CHECKING

from one_dragon.base.config.config_item import ConfigItem
from one_dragon_qt.widgets.app_setting.app_setting_flyout import AppSettingFlyout
from one_dragon_qt.widgets.setting_card.combo_box_setting_card import ComboBoxSettingCard
from one_dragon_qt.widgets.setting_card.spin_box_setting_card import SpinBoxSettingCard
from one_dragon_qt.widgets.setting_card.switch_setting_card import SwitchSettingCard
from one_dragon_qt.widgets.setting_card.yaml_config_adapter import YamlConfigAdapter
from snake_duel.config import BOOSTS, SCORES
from snake_duel.const import APP_ID
from snake_duel.planner import MODES

if TYPE_CHECKING:
    from PySide6.QtWidgets import QVBoxLayout


class SnakeFlyout(AppSettingFlyout):
    def _setup_ui(self, layout: QVBoxLayout) -> None:
        self.mode: ComboBoxSettingCard = ComboBoxSettingCard(icon='',title='挑战策略',
            options_list=[ConfigItem(x,x) for x in MODES],margins=self.card_margins)
        self.boost: ComboBoxSettingCard = ComboBoxSettingCard(icon='',title='单次加速',
            options_list=[ConfigItem(f'超过 {x} 秒' if x else '关闭',x) for x in BOOSTS],margins=self.card_margins)
        self.restart: SwitchSettingCard = SwitchSettingCard(icon='',title='结算后按 J 重开',content='关闭时只玩一局',margins=self.card_margins)
        self.games: SpinBoxSettingCard = SpinBoxSettingCard(icon='',title='最多局数（含首局）',minimum=1,maximum=99,margins=self.card_margins)
        self.score: ComboBoxSettingCard = ComboBoxSettingCard(icon='',title='达到单局分数后停止',
            options_list=[ConfigItem(f'{x//10000} 万' if x else '不限制',x) for x in SCORES],margins=self.card_margins)
        for card in (self.mode,self.boost,self.restart,self.games,self.score):
            layout.addWidget(card)
        self.restart.value_changed.connect(self.games.setEnabled)

    def init_config(self) -> None:
        config = self.ctx.run_context.get_config(app_id=APP_ID,instance_idx=self.ctx.current_instance_idx,group_id=self.group_id)
        for card, field in ((self.mode,'mode'),(self.boost,'boost_seconds'),(self.restart,'restart'),(self.games,'games'),(self.score,'target_score')):
            card.init_with_adapter(YamlConfigAdapter(config,field,getattr(config,field)))
        self.games.setEnabled(config.restart)
