from typing import TYPE_CHECKING, List

from game.core.components.base.base_system import BaseSystem

if TYPE_CHECKING:
    from game.core.components.utils.timer.timer import Timer


class TimerSystem(BaseSystem):
    objects: List[Timer] = []

    @classmethod
    def update(cls, dt: float = 1.0):
        for obj in cls.objects[:]:
            res = obj.update(dt)
            if not res or not obj.is_active:
                cls.objects.remove(obj)
