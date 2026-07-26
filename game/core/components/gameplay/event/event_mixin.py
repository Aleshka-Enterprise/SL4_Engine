from typing import List

from game.core.components.base.base_mixin import BaseMixin
from game.core.components.gameplay.event.events_system import EventsSystem
from game.utils.types import Event


class EventMixin(BaseMixin):
    """Миксин отвечающий за обработку событий, по типу нажатия клавиш, событие мышки и т.п."""

    def __init__(self, event_listener: List[Event] = None, **kwargs):
        self.__event_listener = [] if event_listener is None else event_listener
        super().__init__(**kwargs)

    @property
    def event_listener(self):
        return self.__event_listener

    def toggle_stop_game(self, dt=None) -> None:
        """Переключатель статуса игры (Пауза/Плей)"""
        EventsSystem.landtoggle_freeze()

    @event_listener.setter
    def event_listener(self, value):
        self.__event_listener = value
        EventsSystem.register(self.__event_listener)
