from one_dragon.base.operation.application.application_config import ApplicationConfig
from snake_duel.planner import MODES

SCORES: tuple[int, ...] = (0, 50000, 100000, 300000, 1000000, 3000000, 10000000, 30000000)
BOOSTS: tuple[int, ...] = (0,10,30,60,120)


class SnakeConfig(ApplicationConfig):
    @property
    def mode(self) -> str:
        selected = self.get('mode', MODES[0])
        return selected if selected in MODES else MODES[0]

    @property
    def games(self) -> int:
        return min(99, max(1, int(self.get('games', 1))))

    @property
    def restart(self) -> bool:
        return self.get('restart', False) is True

    @property
    def target_score(self) -> int:
        score = self.get('target_score',0)
        return score if score in SCORES else 0

    @property
    def boost_seconds(self) -> int:
        seconds = self.get('boost_seconds',0)
        return seconds if seconds in BOOSTS else 0
