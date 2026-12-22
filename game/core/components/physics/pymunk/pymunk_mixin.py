from game.core.components.base.base_mixin import BaseMixin
from game.core.components.physics.pymunk.pymunk_system import PymunkSystem

import pymunk


class PymunkBodyMixin(BaseMixin):
    """Компонент: физическое тело объекта на pymunk.

    x/y — левый верхний угол ограничивающего прямоугольника (как в BaseMixin);
    источником истины о позиции является центр pymunk.Body. PymunkSystem
    после каждого шага копирует позицию тела в _x/_y, а запись в x/y
    перемещает тело (телепорт) — так работают MoveMixin и скриптовое
    движение объектов. Рендер/камера читают только _x/_y и потому не
    изменены миграцией.

    Тело регистрируется в PymunkSystem при создании (если auto_register).
    Тип тела (dynamic/static/kinematic) и статус сенсора настраивает
    CollisionMixin по collision_response; PymunkBodyMixin сам по себе
    создаёт динамическое тело.

    Совместим с RenderMixin/AnimationMixin для отрисовки:
    class Foo(PymunkBodyMixin, RenderMixin).
    """

    BODY_TYPES = {
        "dynamic": pymunk.Body.DYNAMIC,
        "static": pymunk.Body.STATIC,
        "kinematic": pymunk.Body.KINEMATIC,
    }

    def __init__(
        self,
        shape: str = "circle",
        mass: float = 1.0,
        elasticity: float = 0.5,
        friction: float = 0.5,
        body_type: str = "static",
        lock_rotation: bool = True,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self._mass = mass
        self._lock_rotation = lock_rotation
        self._shape_kind = shape

        center_x = self._x + self._width / 2
        center_y = self._y + self._height / 2

        body = pymunk.Body(
            mass,
            self._calc_moment(),
            body_type=self.BODY_TYPES.get(body_type, pymunk.Body.DYNAMIC),
        )
        body.position = (center_x, center_y)

        if shape == "circle":
            phys_shape = pymunk.Circle(body, min(self._width, self._height) / 2)
        else:
            phys_shape = pymunk.Poly.create_box(body, (self._width, self._height))

        phys_shape.elasticity = elasticity
        phys_shape.friction = friction

        self._body = body
        self._shape = phys_shape
        self._syncing = False

        if self.auto_register:
            PymunkSystem.register(self)

    def _calc_moment(self) -> float:
        if self._lock_rotation:
            return float("inf")
        if self._shape_kind == "circle":
            return pymunk.moment_for_circle(self._mass, 0, min(self._width, self._height) / 2)
        return pymunk.moment_for_box(self._mass, (self._width, self._height))

    @property
    def mass(self) -> float:
        return self._mass

    @mass.setter
    def mass(self, value: float) -> None:
        """Живая смена массы.

        Масса влияет на: отдачу от пуль (импульс/mass), ответы солвера
        в контактах и долю выталкивания в MTV (_push_ratio — тяжёлый
        объект сильнее сопротивляется выталкиванию). На свободное падение
        не влияет: ускорение гравитации от массы не зависит.
        """
        self._mass = float(value)
        if self._body.body_type == pymunk.Body.DYNAMIC:
            self._body.mass = self._mass
            self._body.moment = self._calc_moment()

    def unlock_rotation(self) -> None:
        self._lock_rotation = False
        if self._body.body_type == pymunk.Body.DYNAMIC:
            self._body.moment = self._calc_moment()

    @property
    def x(self):
        return self._x

    @x.setter
    def x(self, value):
        BaseMixin.x.fset(self, value)
        if not self._syncing:
            self._move_body_to_top_left(value, self._y)

    @property
    def y(self):
        return self._y

    @y.setter
    def y(self, value):
        BaseMixin.y.fset(self, value)
        if not self._syncing:
            self._move_body_to_top_left(self._x, value)

    def _move_body_to_top_left(self, x: float, y: float) -> None:
        """ Двигает тело так, чтобы (x, y) стал левым верхним углом. """
        body = self._body
        if body is None:
            return
        target_x = x + self._width / 2.0
        target_y = y + self._height / 2.0
        if abs(body.position.x - target_x) <= 1e-6 and abs(body.position.y - target_y) <= 1e-6:
            return
        body.position = (target_x, target_y)
        PymunkSystem.SPACE.reindex_shapes_for_body(body)

    @property
    def body(self) -> pymunk.Body:
        """Тело pymunk — источник истины о позиции и скорости"""
        return self._body

    @property
    def shape(self) -> pymunk.Shape:
        return self._shape

    @property
    def velocity(self) -> tuple[float, float]:
        return (self._body.velocity.x, self._body.velocity.y)

    @velocity.setter
    def velocity(self, value: tuple[float, float]) -> None:
        self._body.velocity = value

    def set_position(self, x: float, y: float) -> None:
        self.x = x
        self.y = y

    def set_velocity(self, vx: float, vy: float) -> None:
        self._body.velocity = (vx, vy)

    def set_collision_enabled(self, enabled: bool) -> None:
        shape = self._shape
        if shape is None:
            return
        shape.filter = pymunk.ShapeFilter() if enabled else pymunk.ShapeFilter(categories=0, mask=0)

    def on_size_changed(self) -> None:
        body = self._body

        if body is None or self._shape is None:
            return

        if isinstance(self._shape, pymunk.Circle):
            self._shape.unsafe_set_radius(min(self._width, self._height) / 2.0)
            PymunkSystem.SPACE.reindex_shape(self._shape)
        else:
            old_shape = self._shape
            new_shape = pymunk.Poly.create_box(body, (self._width, self._height))
            new_shape.elasticity = old_shape.elasticity
            new_shape.friction = old_shape.friction
            new_shape.sensor = old_shape.sensor
            new_shape.filter = old_shape.filter
            PymunkSystem.SPACE.remove(old_shape)
            PymunkSystem.SPACE.add(new_shape)
            self._shape = new_shape

        self._move_body_to_top_left(self._x, self._y)

    def on_collision(self, other: "PymunkBodyMixin") -> None:
        """ Обработчик события: тела контактируют. """
        pass

    def on_touched(self, other: "PymunkBodyMixin") -> None:
        """ Обработчик события: первое касание другого тела (фаза begin). """
        pass

    def on_landed(self, other: "PymunkBodyMixin") -> None:
        """ Обработчик события: на это тело приземлился объект с гравитацией. """
        pass

    def _sync_from_body(self) -> None:
        """ Копирует позицию тела в _x/_y через сеттеры BaseMixin (с dirty-rect). """

        self._syncing = True
        try:
            self.x = self._body.position.x - self._width / 2
            self.y = self._body.position.y - self._height / 2
        finally:
            self._syncing = False

    def destroy(self) -> None:
        PymunkSystem.destroy(self)
        return super().destroy()
