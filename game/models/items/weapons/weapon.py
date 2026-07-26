from random import randint
from typing import TYPE_CHECKING, Literal, Tuple

from game.core.components.audio import AudioMixin
from game.core.components.phisics.collision.collision_mixin import CollisionMixin
from game.core.components.phisics.collision.collision_types import CollisionResponseTypes
from game.core.components.phisics.gravity import GravityMixin
from game.core.components.utils.timer import TimerMixin
from game.core.storage import storage
from game.models.items.item import Item

if TYPE_CHECKING:
    from game.models.entities.entity import Entity


class Weapon(Item, AudioMixin, CollisionMixin, TimerMixin, GravityMixin):
    def __init__(
        self,
        offset_x: int,
        offset_y: int,
        entity: Entity | None = None,
        cooling_down: int = 0.5,
        delete_after_death: bool = False,
        gravity: float = 1000,
        damage: float = 1,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self._init_audio_mixin()

        self._entity = entity

        self.offset_x = offset_x
        self.offset_y = offset_y
        self.cooling_down = cooling_down
        self.delete_after_death = delete_after_death
        self.vel_y = 0
        self.gravity = gravity
        self.weapon_is_ready = True
        self.damage = damage
        self.collision_response = CollisionResponseTypes.PUSH
        self._direction = "left"
        self.is_pickable = True

    @property
    def item_type(self):
        return "weapon"

    @property
    def entity(self):
        return self._entity

    @property
    def direction(self):
        if self.entity and hasattr(self.entity, "direction"):
            return self.entity.direction
        return self._direction

    @direction.setter
    def direction(self, value: Literal["left", "right"]):
        self._direction = value

    @entity.setter
    def entity(self, value):
        self.used_colision = not bool(value)
        self._entity = value

    def chenge_weapon_status(self, value):
        self.weapon_is_ready = value

    def can_atack(self) -> bool:
        return self.weapon_is_ready

    def attack(self) -> None:
        if self.can_atack():
            self.play_sound("shoot")
            self.add_timer(
                lambda: self.chenge_weapon_status(True), seconds=self.cooling_down, loop=False
            )
            self.chenge_weapon_status(False)

    def update_before_render(self, dt):
        if self.entity and hasattr(self.entity, "direction"):
            direction = self.entity.direction
            self.y = self.entity.y + self.offset_y
            self.x = self.entity.x + self.offset_x
            if direction == "right":
                self.x += self.entity.width

    def destroy(self) -> None:
        if self.entity:
            self.entity = None
        if self in storage.items and self.delete_after_death:
            storage.items.remove(self)
