from typing import TYPE_CHECKING

from game.core.components.audio import AudioMixin
from game.core.components.gameplay.corpse import CorpseMixin
from game.core.components.gameplay.health import HealthMixin
from game.core.components.physics.collision.collision_mixin import CollisionMixin
from game.core.components.physics.collision.collision_types import CollisionResponseTypes
from game.core.components.physics.gravity import GravityMixin
from game.core.components.render import AnimationMixin

if TYPE_CHECKING:
    from game.models.items.weapons.weapon import Weapon


class Entity(
    CorpseMixin,
    AnimationMixin,
    HealthMixin,
    AudioMixin,
    CollisionMixin,
    GravityMixin,
):
    """Базовый класс сущностей"""

    def __init__(self, weapon: Weapon = None, fraction: str = None, z_index: int = 4, **kwargs):
        super().__init__(**kwargs)
        self.collision_response = CollisionResponseTypes.PUSH
        self._init_audio_mixin()

        self.is_enemy = False
        self.weapon: Weapon = weapon
        self.fraction: str = fraction

        if self.weapon:
            self.weapon.entity = self

        self.z_index = z_index

    def on_died(self) -> None:
        if self.weapon:
            self.weapon.destroy()
            self.weapon = None
        if self.destroy_after_dead:
            self.destroy()
        else:
            self.enable_corpse_mode()
        return super().on_died()

    def drop_weapon(self, dt=None):
        if self.weapon:
            self.weapon.entity = None
            self.weapon = None
