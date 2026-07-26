from game.core.components.base.base_mixin import BaseMixin
from game.core.components.physics.physic_system import PhysicSystem


class GravityMixin(BaseMixin):
    GRAVITY = 1800.0

    def __init__(self, gravity_scale: float = 1.0, **kwargs):
        super().__init__(**kwargs)

        self.vel_y = 0.0
        self.is_on_ground = False
        self.has_gravity = True
        self.gravity_scale = gravity_scale

        if self.auto_register:
            PhysicSystem.register(self)

    @property
    def gravity(self) -> float:
        """Итоговая гравитация объекта = глобальная × вес"""
        return self.GRAVITY * self.gravity_scale

    def on_land(self, platform: BaseMixin) -> None:
        """Слушатель события: объект приземлился"""
        pass

    def destroy(self) -> None:
        PhysicSystem.destroy(self)
        return super().destroy()
