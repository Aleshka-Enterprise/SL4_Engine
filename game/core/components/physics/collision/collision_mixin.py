import pymunk
from game.core.components.physics.collision.collision_types import CollisionResponseTypes
from game.core.components.physics.move.move_mixin import MoveMixin
from game.core.components.physics.pymunk import PymunkBodyMixin, PymunkSystem


class CollisionMixin(PymunkBodyMixin):
    """Миксин отвечающий за добавление и обработку коллизии.

    Владеет pymunk-телом (наследник PymunkBodyMixin) и маппит
    collision_response на тип тела:
    - PUSH   -> динамическое тело (выталкивается и выталкивает другие);
    - STATIC -> статичное, а при наличии MoveMixin — кинематичное;
    - IGNORE -> сенсор (события есть, выталкиваний нет); с MoveMixin и без
      гравитации — кинематичный сенсор (пули: не падают, телепортируются
      MoveMixin, события begin приходят).

    collision_response и used_collision — свойства с сеттерами: сущности
    (Entity, Plane, Weapon) выставляют их после super().__init__(), поэтому
    тело перенастраивается на лету. Смена body_type запрещена pymunk внутри
    колбэков коллизий — сеттер должен вызываться вне шага физики.
    """

    def __init__(
        self,
        used_collision: bool = True,
        collision_response: CollisionResponseTypes = CollisionResponseTypes.STATIC,
        collision_ignore_list: list["CollisionMixin"] | None = None,
        **kwargs,
    ):
        kwargs.setdefault("shape", "box")
        kwargs.setdefault("elasticity", 0.0)
        kwargs.setdefault("lock_rotation", True)
        super().__init__(**kwargs)

        self.collision_ignore_list = collision_ignore_list or []
        self.has_collision = True
        self.collision_response = collision_response
        self.used_collision = used_collision

    @property
    def used_collision(self):
        return self._used_collision

    @used_collision.setter
    def used_collision(self, value: bool):
        self._used_collision = value
        self.set_collision_enabled(value)

    @property
    def collision_response(self):
        return self._collision_response

    @collision_response.setter
    def collision_response(self, value: CollisionResponseTypes):
        self._collision_response = value
        body = getattr(self, "_body", None)
        if body is None:
            return

        if value == CollisionResponseTypes.IGNORE:
            self._shape.sensor = True
            if getattr(self, "has_gravity", False):
                body.body_type = pymunk.Body.DYNAMIC
            elif isinstance(self, MoveMixin):
                body.body_type = pymunk.Body.KINEMATIC
            else:
                body.body_type = pymunk.Body.DYNAMIC
        else:
            self._shape.sensor = False
            if value == CollisionResponseTypes.PUSH:
                body.body_type = pymunk.Body.DYNAMIC
            elif isinstance(self, MoveMixin):
                body.body_type = pymunk.Body.KINEMATIC
            else:
                body.body_type = pymunk.Body.STATIC

        if body.body_type == pymunk.Body.DYNAMIC:
            body.mass = self._mass
            body.moment = self._calc_moment()

    def get_visible_collision_objects(self):
        """Возвращает снапшот видимых коллайдеров. Только для чтения"""
        return tuple(PymunkSystem._visible_collision_objects)

    def check_collision(self, rect, ignore_list=None) -> "CollisionMixin" | None:
        """Проверка столкновения"""
        if ignore_list is None:
            ignore_list = []
        return PymunkSystem.check_collision(rect, ignore_list)

    def on_landed(self, obj: "CollisionMixin") -> None:
        """Обработчик события: объект приземлился"""
        self.on_touched(obj)

    def on_touched(self, obj: "CollisionMixin") -> None:
        """Обработчик события: объект был тронут (первое касание, фаза begin)"""
        pass
