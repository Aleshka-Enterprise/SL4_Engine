from typing import Callable


class Timer:
    def __init__(
        self,
        time: int,
        callback: Callable,
        loop: bool = False,
        persistent: bool = False,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self.time = time
        self.base_time = time
        self.callback = callback
        self.loop = loop
        self.__persistent = persistent
        self.__is_frozen = False
        self.__is_active = True

    @property
    def is_active(self):
        return self.__is_active

    @property
    def is_frozen(self):
        return self.__is_frozen

    @property
    def persistent(self):
        return self.__persistent

    def update(self, dt=1.0) -> bool:
        """Обновление таймера. Возвращает bool - жив ли таймер"""
        if not self.is_active:
            return False
        if self.is_frozen:
            return True

        self.time -= dt

        if self.time <= 0:
            self.callback()

            if self.loop:
                self.time = self.base_time
            else:
                return False

        return True

    def delete_timer(self):
        self.__is_active = False

    def freeze_timer(self):
        self.__is_frozen = True

    def continue_timer(self):
        self.__is_frozen = False
