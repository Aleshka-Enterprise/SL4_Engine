from game.core.components.physics.gravity.gravity_mixin import GravityMixin


class JumpMixin(GravityMixin):
    def __init__(
        self,
        jump_height: float = 160.0,
        max_jump_count: int = 1,
        **kwargs
    ):
        super().__init__(**kwargs)

        self._is_jumping = False
        self._is_on_ground = False
        self.jump_height = jump_height
        self.max_jump_count = max_jump_count
        self.current_jump_count = 0

    @property
    def is_on_ground(self):
        return self._is_on_ground

    @is_on_ground.setter
    def is_on_ground(self, value: bool):
        if value:
            self.current_jump_count = 0
        self._is_on_ground = value
        self._is_jumping = not value

    @property
    def is_jumping(self):
        return self._is_jumping

    @property
    def jump_force(self) -> float:
        """Начальная скорость прыжка (считается из высоты и времени)"""
        return - (2 * self.gravity * self.jump_height) ** 0.5

    def can_jump(self) -> bool:
        """Проверка, можно ли совершить сейчас прыжок"""
        return self.max_jump_count and self.max_jump_count > self.current_jump_count

    def on_start_jump(self) -> None:
        """Обработчик событий: начало прыжка"""
        pass

    def on_end_jump(self) -> None:
        """Обработчик события: конец прыжка"""
        pass

    def jump(self, dt=None) -> None:
        """Прыжок"""
        if self.can_jump():
            self._is_jumping = True
            self.current_jump_count += 1
            self.vel_y = self.jump_force
            self.on_start_jump()
