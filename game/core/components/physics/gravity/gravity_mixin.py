from game.core.components.base.base_mixin import BaseMixin


class GravityMixin(BaseMixin):
    GRAVITY = 1800.0

    def __init__(self, gravity_scale: float = 1.0, **kwargs):
        super().__init__(**kwargs)

        self.has_gravity = True
        self.gravity_scale = gravity_scale
        self._is_on_ground = False

    @property
    def gravity(self) -> float:
        """Итоговая гравитация объекта = глобальная × вес"""
        return self.GRAVITY * self.gravity_scale

    @property
    def vel_y(self) -> float:
        """Вертикальная скорость тела (body.velocity.y)"""
        body = getattr(self, "_body", None)
        return body.velocity.y if body is not None else 0.0

    @vel_y.setter
    def vel_y(self, value: float) -> None:
        body = getattr(self, "_body", None)
        if body is not None:
            body.velocity = (body.velocity.x, value)

    @property
    def is_on_ground(self) -> bool:
        return self._is_on_ground

    @is_on_ground.setter
    def is_on_ground(self, value: bool) -> None:
        self._is_on_ground = value

    def on_land(self, platform: BaseMixin) -> None:
        """Слушатель события: объект приземлился"""
        pass
