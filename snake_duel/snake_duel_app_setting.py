from one_dragon_qt.services.app_setting.app_setting_provider import AppSettingProvider, SettingType
from snake_duel.const import APP_ID


class SnakeSettings(AppSettingProvider):
    app_id: str = APP_ID
    setting_type: SettingType = SettingType.FLYOUT

    @staticmethod
    def get_setting_cls() -> type:
        from snake_duel.flyout import SnakeFlyout
        return SnakeFlyout
