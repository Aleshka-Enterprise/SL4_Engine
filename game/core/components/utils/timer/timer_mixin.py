from pyclbr import Function
from typing import List

from game.core.components.base.base_mixin import BaseMixin
from game.core.components.utils.timer.timer_system import TimerSystem
from game.core.components.utils.timer.timer import Timer


class TimerMixin(BaseMixin):
    """Миксин отвечающий за добавлеине и работу с таймерами"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._timers_list: List[Timer] = []

    def add_timer(
        self,
        callback: Function,
        seconds: int = 0,
        loop: bool = False,
        call_immediately: bool = False,
        persistent: bool = False
    ) -> Timer:
        time = seconds

        if call_immediately:
            callback()

        new_timer = Timer(time, callback, loop, persistent)

        TimerSystem.register(new_timer)
        self._timers_list.append(new_timer)

        return new_timer

    def delete_timer(self, timer: Timer):
        self._timers_list.remove(timer)
        timer.delete_timer()

    def destroy(self):
        for timer in self._timers_list:
            if not timer.is_active or not timer.persistent:
                timer.delete_timer()
        self._timers_list = []

        return super().destroy()
