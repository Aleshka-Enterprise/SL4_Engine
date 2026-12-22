import math
import random

from pygame import Rect

from game.core.components.physics.collision.collision_mixin import CollisionMixin


class CorpseMixin(CollisionMixin):
    def __init__(
        self,
        corpse_lifetime: float | None = None,
        corpse_tumble: float = 5.0,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self.corpse_lifetime = corpse_lifetime
        self.corpse_tumble = corpse_tumble
        self._is_corpse = False
        self._corpse_time = 0.0

    @property
    def is_corpse(self) -> bool:
        return self._is_corpse

    @property
    def rect(self):
        """Ограничивающий прямоугольник с учётом поворота.

        Базовый rect — axis-aligned (w×h) и для повёрнутого тела описывает
        «невидимую стоячую коробку»: по нему работают MTV-выталкив, LOS
        врагов и коллизии через check_collision. Для повёрнутого тела
        возвращаем истинный world-AABB шейпа.
        """
        base = CollisionMixin.rect.fget(self)
        body = getattr(self, "_body", None)
        if body is None:
            return base

        angle = body.angle

        if abs(math.sin(angle)) <= 0.02:
            # Не повёрнуто (или ровно вверх ногами) — базовый rect точен
            return base

        half_w = self._width / 2.0
        half_h = self._height / 2.0
        world_half_w = half_w * abs(math.cos(angle)) + half_h * abs(math.sin(angle))
        world_half_h = half_w * abs(math.sin(angle)) + half_h * abs(math.cos(angle))
        return Rect(
            body.position.x - world_half_w,
            body.position.y - world_half_h,
            world_half_w * 2,
            world_half_h * 2,
        )

    def enable_corpse_mode(self) -> None:
        self._is_corpse = True
        self._corpse_time = self.corpse_lifetime

        unlock_rotation = getattr(self, "unlock_rotation", None)
        if unlock_rotation is not None:
            unlock_rotation()

        body = getattr(self, "_body", None)
        if body is None:
            return

        # Тело обязано упасть: стоящий box на земле устойчив, а трение
        # гасит даже заметное вращение за ~0.2с (μ=0.5, гравитация 1800).
        # Поэтому при смерти даём импульс, смещённый выше центра масс —
        # и снос, и крутящий момент — плюс гарантированный минимум
        # angular_velocity (рандом near 0 оставлял трупы «стоячими»)
        sign = 1.0 if random.random() < 0.5 else -1.0
        power = random.uniform(200.0, 350.0)
        hit_point = (body.position.x, body.position.y - self._height * 0.35)
        body.apply_impulse_at_world_point((sign * power, -power * 0.35), hit_point)
        # Угловое демпфирование гасит накопление вращения от повторных
        # попаданий (каждый импульс добавляет свою угловую скорость)
        body.angular_damping = 1.0
        body.angular_velocity = sign * random.uniform(self.corpse_tumble * 0.6, self.corpse_tumble)

    def apply_hit_impulse(self, direction: str = "right", damage: float = 0.0) -> None:
        """Импульс от попадания пули в труп: отбрасывание по направлению пули + кувырок.

        Прикладывается смещённой выше центра масс точкой — так возникает
        крутящий момент (тело кувыркается, а не скользит шайбой). Вызывается
        из колбэка коллизий: изменение velocity/angular_velocity внутри шага
        для pymunk безопасно.
        """
        body = getattr(self, "_body", None)
        if body is None:
            return

        # Расчёт силы толчка
        # TODO перевести расчёт силы от импульса (масса на ускарение)
        power = 300.0 + min(damage, 50.0) * 4.0
        vx = power if direction == "right" else -power
        hit_point = (body.position.x, body.position.y - self._height * 0.35)
        body.apply_impulse_at_world_point((vx, -power * 0.5), hit_point)

    def update_before_render(self, dt) -> None:
        if self._is_corpse:
            self._sync_rotation_from_body()
            if self.corpse_lifetime is not None:
                self._corpse_time -= dt
                if self._corpse_time <= 0:
                    self.destroy()
                    return

        return super().update_before_render(dt)

    def _sync_rotation_from_body(self) -> None:
        body = getattr(self, "_body", None)

        if body is None:
            return

        # Знак инвертируется: pymunk считает angle против часовой
        rotation = -math.degrees(body.angle) % 360.0

        if abs(rotation - self.rotation) > 0.01:
            self.rotation = rotation
