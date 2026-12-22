from typing import TYPE_CHECKING, Optional

from game.core.components.render.particle import ParticleMixin
from game.core.components.utils.timer import TimerMixin
from game.core.components.utils.timer.timer import Timer
from game.models.shoot.shoot import Shoot

if TYPE_CHECKING:
    from game.models.entities.entity import Entity


class Poison(Shoot, ParticleMixin, TimerMixin):
    def __init__(self, expiration_time, **kwargs):
        super().__init__(**kwargs)
        self._expiration_time: Optional[int] = expiration_time
        self.entity_old_color: Optional[str] = None
        self.poison_entity_timer: Optional[Timer] = None

        self.particle_timer: Timer = self.add_timer(
            self.render_poison_particles, seconds=0, loop=True
        )

    def render_poison_particles(self) -> None:
        self.add_explosion_particles(self.x, self.y, self.color, 5)

    @property
    def expiration_time(self):
        return self._expiration_time

    def _expire(self) -> None:
        if self.poison_entity_timer is not None:
            self.poison_entity_timer.delete_timer()
            self.poison_entity_timer = None
        self.destroy()

    def _on_bullet_hit(self, value: Entity) -> None:
        """Вызывается при попадании пули"""
        self.add_explosion_particles(value.x, value.y, self.color, 5)
        self.hit_entity.take_damage(self.damage)

        if not self.hit_entity or (
            self.hit_entity and self.hit_entity.hp <= 0 and self.poison_entity_timer
        ):
            self.poison_entity_timer.delete_timer()
            self.poison_entity_timer = None

    @Shoot.hit_entity.setter
    def hit_entity(self, value: Entity):
        if value != self._hit_entity and not value.is_dead:
            self.entity_old_color = value.color
            self._hit_entity = value
            value.color = "#004600"
            self.poison_entity_timer = self.add_timer(
                lambda: self._on_bullet_hit(value), seconds=0, loop=True, persistent=True
            )
            self.add_timer(
                self._expire,
                seconds=self.expiration_time,
                loop=False,
            )
            self.particle_timer.delete_timer()
        super(Poison, Poison).hit_entity.__set__(self, value)

    def update_before_render(self, dt) -> None:
        if self.hit_entity and self.hit_entity.hp > 0:
            self.hit_entity.color = self.entity_old_color
            self.hit_entity = None
            self.destroy()

        return super().update_before_render(dt)
