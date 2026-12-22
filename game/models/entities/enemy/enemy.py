from game.core.components.physics.move.move_mixin import MoveMixin
from game.core.components.render.particle import ParticleMixin
from game.core.components.utils.timer import TimerMixin
from game.core.storage import storage
from game.models.entities.entity import Entity


class Enemy(Entity, ParticleMixin, TimerMixin, MoveMixin):
    def __init__(
        self,
        target: Entity = None,
        melee_damage: int = 10,
        patrol_distance: int = 200,
        viewing_radius: int = 500,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.attack_timer = None
        self.is_enemy = True
        self.target = target or storage.player
        self.melee_damage = melee_damage
        self.target_is_detected = False
        self.patrol_distance = patrol_distance
        self.patrol_points = [self.x - patrol_distance, self.x + patrol_distance]
        self.viewing_radius = viewing_radius

    @property
    def target_is_detected(self):
        return self._target_is_detected

    @target_is_detected.setter
    def target_is_detected(self, value):
        if self.is_dead:
            value = False
        if value and self.weapon and self._target_is_detected != value:
            self.attack_timer = self.add_timer(
                self.weapon.attack,
                loop=True,
                seconds=self.weapon.cooling_down,
                call_immediately=True,
            )
        elif not value and self.attack_timer:
            self.attack_timer.delete_timer()

        self._target_is_detected = value

    def on_died(self):
        self.target_is_detected = False

        return super().on_died()

    def take_damage(self, damage):
        if self.is_dead:
            return

        if not self.target_is_detected:
            self.add_timer(lambda: setattr(self, "target_is_detected", True), 0.1)

        return super().take_damage(damage)

    def can_move(self, new_x, new_y):
        res = super().can_move(new_x, new_y)
        if not res and hasattr(self, "is_jumping"):
            self.jump()
        return res

    def can_see_target(self):
        if self.target and (
            (self.x < self.target.x and self.direction == "left")
            or (self.x > self.target.x and self.direction == "right")
        ):
            return False
        
        return not any(
            obstacle.rect.clipline(self.rect.center, self.target.rect.center)
            for obstacle in self.get_visible_collision_objects()
            if obstacle != self and obstacle != self.target
        )

    def patrol(self, dt):
        self.move(self.direction, dt)
        if self.direction == "left" and self.patrol_points[0] > self.x:
            self.direction = "right"
        elif self.direction == "right" and self.patrol_points[1] < self.x:
            self.direction = "left"

        if (
            self.target
            and abs(self.target.x - self.x) < self.viewing_radius
            and self.can_see_target()
        ):
            self.target_is_detected = True

    def update_before_render(self, dt):
        if self.is_corpse:
            return super().update_before_render(dt)
        if not self.target_is_detected or not self.target:
            self.patrol(dt)
        if self.target_is_detected:
            self.move("left" if self.x > self.target.x else "right", dt)
            if self.target.y < self.y and hasattr(self, "is_jumping"):
                self.jump()

        return super().update_before_render(dt)
