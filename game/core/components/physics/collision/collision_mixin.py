from game.core.components.base.base_mixin import BaseMixin
from game.core.components.physics.collision.collision_types import CollisionResponseTypes
from game.core.components.physics.physic_system import PhysicSystem


class CollisionMixin(BaseMixin):
    """Миксин отвечающий за добавление и обработку коллизии"""

    def __init__(
        self,
        used_collision: bool = True,
        collision_response: CollisionResponseTypes = CollisionResponseTypes.STATIC,
        collision_ignore_list: list["CollisionMixin"] | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self.used_collision = used_collision
        self.collision_response = collision_response
        self.collision_ignore_list = collision_ignore_list or []
        self.has_collision = True

        PhysicSystem.register(self)

    @property
    def used_collision(self):
        return self._used_collision

    @used_collision.setter
    def used_collision(self, value: bool):
        self._used_collision = value

    def check_collision(self, rect, ignore_list=None) -> "CollisionMixin" | None:
        """Проверка столкновения"""
        if ignore_list is None:
            ignore_list = []
        return PhysicSystem.check_collision(rect, ignore_list)

    def destroy(self) -> None:
        PhysicSystem.destroy(self)
        return super().destroy()

    def on_collision(self, obj: "CollisionMixin") -> None:
        """Обработчик события: объект столкнулся"""
        self.on_touched(obj)

    def on_landed(self, obj: "CollisionMixin") -> None:
        """Обработчик события: объект приземлился"""
        self.on_touched(obj)

    def on_touched(self, obj: "CollisionMixin") -> None:
        """Обработчик события: объект был тронут"""
        pass
