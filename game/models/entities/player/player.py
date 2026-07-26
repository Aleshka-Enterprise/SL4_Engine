from typing import Literal, Tuple

from game.core.components.gameplay.event import EventMixin
from game.core.components.gameplay.interactive.interactive_mixin import InteractiveMixin
from game.core.components.physics.jump import JumpMixin
from game.core.components.physics.move.move_mixin import MoveMixin
from game.core.components.utils.timer.timer_mixin import TimerMixin
from game.core.storage import storage
from game.models.entities.entity import Entity
from game.models.ui.status_bar import StatusBar
from game.settings import DISPLAY, KEYS
from game.utils.types import Event, EventState
from reaktiv import Computed, Signal


class Player(Entity, JumpMixin, EventMixin, MoveMixin, TimerMixin, InteractiveMixin):
    def __init__(self, energy: int = 350, **kwargs):
        super().__init__(**kwargs)

        self.energy = Signal(energy)
        self._is_sitting = Signal(False)
        self.max_energy = energy
        self.default_height: float = self.height
        self.max_jump_count = 2
        self.energy_per_second = 10

        self.event_listener = [
            Event(KEYS.ATTACK, EventState.KEY_PRESSED, self.attack),
            Event(KEYS.LEFT, EventState.KEY_PRESSED, lambda dt: self.move("left", dt)),
            Event(KEYS.RIGHT, EventState.KEY_PRESSED, lambda dt: self.move("right", dt)),
            Event(KEYS.JUMP, EventState.KEY_DOWN, self.jump),
            Event(KEYS.RUN, EventState.KEY_DOWN, self.speed_boost),
            Event(KEYS.SIT, EventState.KEY_DOWN, self.sit),
            Event(KEYS.INTERACT, EventState.KEY_DOWN, self.take_item),
            Event(KEYS.DROP, EventState.KEY_DOWN, self.drop_weapon),
            Event(KEYS.RUN, EventState.KEY_UP, self.stop_speed_boost),
            Event(KEYS.SIT, EventState.KEY_UP, self.stand_up),
        ]

        storage.player = self

        self.add_timer(self.regenerate_energy, loop=True, seconds=0.1)

        # HP
        StatusBar(
            target=self,
            current_attr="hp",
            max_value=self.max_hp,
            color="#e74c3c",
            x=DISPLAY.WIDTH - 220,
            y=20,
            width=200,
            height=16,
        )

        # Energy
        StatusBar(
            target=self,
            current_attr="energy",
            max_value=self.max_energy,
            color="#00FF00",
            x=DISPLAY.WIDTH - 220,
            y=44,
            width=200,
            height=14,
        )

    def regenerate_energy(self):
        if self.energy() < self.max_energy:
            self.energy.set(min(self.max_energy, self.energy() + self.energy_per_second))

    def can_jump(self):
        if self.energy() < 100 or self.is_sitting:
            return False
        return super().can_jump()

    def on_start_jump(self) -> None:
        self.energy.set(self.energy() - 100)
        return super().on_start_jump()

    @property
    def is_sitting(self):
        return self._is_sitting()

    @is_sitting.setter
    def is_sitting(self, value):
        if self._is_sitting() != value:
            self._is_sitting.set(value)

    def sit(self, dt=None) -> None:
        self.is_sitting = True
        self.height = self.height // 2
        self.speed = self.base_speed // 2

    def stand_up(self, dt=None) -> None:
        self.is_sitting = False
        self.height = self.default_height
        self.speed = self.base_speed

    def on_died(self) -> None:
        return super().on_died()

    def on_take_damage(self):
        self.play_sound("damage")
        return super().on_take_damage()

    def on_move(self) -> None:
        if self.is_on_ground and not self.is_sitting and not self.is_running:
            self.play_sound("move")
        if self.is_running:
            self.energy.set(self.energy() - 3)
        return super().on_move()

    def move(self, direction: Literal["left", "right"], dt) -> Tuple[float, float]:
        """Движение Игрока"""
        if self.is_running and (self.energy() < 10 or self.is_sitting):
            self.stop_speed_boost()
        return super().move(direction, dt)

    @Computed
    def can_run(self):
        return self.energy() > 50 and not self._is_sitting()

    def attack(self, dt=None):
        if self.weapon:
            self.weapon.attack()

    def take_item(self, dt=None) -> None:
        item = super().take_item(ignore=[self.weapon])
        if item and item.item_type == "weapon" and not item.entity:
            if self.weapon:
                self.weapon.entity = None
            self.weapon = item
            self.weapon.entity = self