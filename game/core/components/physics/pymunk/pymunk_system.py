import math

from game.core.components.base.base_system import BaseSystem
from game.core.components.physics.collision.collision_types import CollisionResponseTypes
from game.core.components.physics.gravity import GravityMixin
from game.core.storage import storage

import pymunk


class PymunkSystem(BaseSystem):
    """Физика на pymunk (Chipmunk2D) — единственная физическая система движка.

    Система координат совпадает с движковой: y вниз, величина гравитации
    равна GravityMixin.GRAVITY. В pymunk 7.4 у тела нет gravity_scale,
    поэтому гравитация space обнулена, а перед каждым шагом каждое
    динамическое тело получает ускорение GRAVITY * gravity_scale (объекты
    без GravityMixin считаются с scale 1.0). Порядок «сначала скорость,
    потом позиция» — полунеявная схема Эйлера, как в старой PhysicSystem.

    Шаг фиксированный (STEP) с аккумулятором: при просадках FPS накапливается
    максимум MAX_STEPS_PER_FRAME шагов за кадр, остаток отбрасывается.

    Зона ответственности:
    - регистрация тел объектов (PymunkBodyMixin/CollisionMixin);
    - диспетчеризация событий коллизий: begin -> on_touched (первое касание),
      post_solve -> on_collision (каждый шаг контакта), с учётом
      collision_ignore_list;
    - детект земли для объектов с гравитацией (сегментный запрос вниз от низа
      тела): is_on_ground, при переходе — on_land/on_landed; проникновение
      компенсируется подъёмом на точную кромку платформы (дельта-гравитация
      даёт солверу равновесное проникновение ~5px, старая PhysicSystem
      ставила объект ровно на грань MTV-выталкиванием);
    - мгновенный MTV-выталкив PUSH-объектов, телепортированных MoveMixin
      внутрь чужой геометрии (_resolve_penetrations — семантика старой
      PhysicSystem.apply_collision; без него солвер выталкивал бы их
      постепенно, и игрок «проваливался» бы в блоки);
    - список видимых коллайдеров для Lines of Sight врагов и F3-отладки
      (обновляется из RenderSystem.update_render_objects);
    - синхронизация позиций тел в _x/_y после каждого шага — рендер и камера
      читают именно их, поэтому миграция их не затрагивает.

    Сон тел в pymunk по умолчанию выключен (sleep_time_threshold = inf) —
    телепортируемые тела (MoveMixin) не засыпают.
    """

    STEP = 1 / 60
    MAX_STEPS_PER_FRAME = 5

    SPACE = pymunk.Space()
    # Гравитация space обнулена: pymunk 7.4 не поддерживает пообъектный
    # gravity_scale, поэтому гравитацию начисляет _apply_gravity перед шагом
    SPACE.gravity = (0.0, 0.0)

    _accumulator = 0.0
    _body_to_obj: dict = {}
    _handlers_ready = False
    _in_step = False
    _pending_remove: list = []
    _visible_collision_objects: list = []

    @classmethod
    def _ensure_handlers(cls) -> None:
        """Единственный глобальный обработчик коллизий (перезапись pair'ов в pymunk
        затрёт предыдущий), диспетчеризация — через карту body -> объект."""
        if cls._handlers_ready:
            return
        cls._handlers_ready = True
        cls.SPACE.on_collision(None, None, begin=cls._on_begin, post_solve=cls._on_post_solve)

    @classmethod
    def _dispatch(cls, arbiter, handler_name: str) -> None:
        shapes = arbiter.shapes
        if len(shapes) < 2:
            return
        obj_a = cls._body_to_obj.get(shapes[0].body)
        obj_b = cls._body_to_obj.get(shapes[1].body)
        if obj_a is None or obj_b is None:
            return

        handler_a = getattr(obj_a, handler_name)
        handler_b = getattr(obj_b, handler_name)
        if obj_b not in getattr(obj_a, "collision_ignore_list", ()):
            handler_a(obj_b)
        if obj_a not in getattr(obj_b, "collision_ignore_list", ()):
            handler_b(obj_a)

    @classmethod
    def _on_begin(cls, arbiter, space, data=None) -> None:
        cls._dispatch(arbiter, "on_touched")

    @classmethod
    def _on_post_solve(cls, arbiter, space, data=None) -> None:
        cls._dispatch(arbiter, "on_collision")

    @classmethod
    def _add_object(cls, item) -> None:
        cls._ensure_handlers()
        cls.SPACE.add(item._body, item._shape)
        cls._body_to_obj[item._body] = item

    @classmethod
    def _remove_object(cls, item) -> None:
        cls._body_to_obj.pop(item._body, None)
        if cls._in_step:
            # Удаление из space внутри шага откладываем до конца шага:
            # on_touched может уничтожить объект (пуля, Plane) прямо в колбэке
            cls._pending_remove.append(item)
        else:
            cls.SPACE.remove(item._body, item._shape)

    @classmethod
    def _clear_space(cls) -> None:
        for shape in list(cls.SPACE.shapes):
            cls.SPACE.remove(shape)
        for body in list(cls.SPACE.bodies):
            cls.SPACE.remove(body)
        cls._body_to_obj.clear()
        cls._pending_remove.clear()
        cls._visible_collision_objects.clear()
        cls._accumulator = 0.0

    @classmethod
    def on_change_objects_list(cls, action, item=None) -> None:
        if action == "append":
            cls._add_object(item)
        elif action == "extend":
            for obj in item:
                cls._add_object(obj)
        elif action == "remove":
            cls._remove_object(item)
        elif action == "clear":
            cls._clear_space()
        cls.update_visible_objects(storage.render_objects_list)
        return super().on_change_objects_list(action, item)

    @classmethod
    def update_visible_objects(cls, visible_objects) -> None:
        """Обновляет список видимых коллайдеров (LOS врагов, F3-отладка).

        Вызывается из RenderSystem.update_render_objects — в той же точке,
        что и старая PhysicSystem.update_visible_objects.
        """
        cls._visible_collision_objects = [
            elem
            for elem in cls.objects
            if elem in visible_objects and hasattr(elem, "collision_response")
        ]

    @classmethod
    def check_collision(cls, rect, ignore_list=None, collisionTypes=None):
        """Проверка столкновения по видимым коллайдерам (семантика старой PhysicSystem)"""
        if ignore_list is None:
            ignore_list = []
        for collision_object in cls._visible_collision_objects:
            if (
                collision_object.used_collision
                and collision_object not in ignore_list
                and rect.colliderect(collision_object.rect)
                and (not collisionTypes or collision_object.collision_response in collisionTypes)
            ):
                return collision_object
        return None

    @classmethod
    def _apply_gravity(cls) -> None:
        """Эмулированная гравитация: space.gravity = 0, каждое динамическое
        тело перед шагом получает ускорение GRAVITY * gravity_scale.
        Объекты без GravityMixin (PhysicsBall, сброшенное оружие) падают
        с scale 1.0; статика и кинематика гравитацию не получают."""
        base_gravity = GravityMixin.GRAVITY
        dynamic = pymunk.Body.DYNAMIC
        for item in cls.objects:
            body = getattr(item, "_body", None)
            if body is None or body.body_type != dynamic:
                continue
            scale = getattr(item, "gravity_scale", 1.0)
            body.velocity = (body.velocity.x, body.velocity.y + base_gravity * scale * cls.STEP)

    @classmethod
    def _rotated_half_height(cls, item) -> float:
        """Половина высоты ограничивающего прямоугольника С учётом поворота.

        Для неповёрнутого тела равна item.height / 2; для вращающегося
        (труп кувыркается) world-AABB выше: hw*|sin| + hh*|cos|. rect-версия
        (item.height/2) для лежащего тела даёт ошибку до (h-w)/2 пикселей —
        детект земли и snap начинали «качаться» на этой ошибке.
        """
        body = item._body
        shape = item._shape
        if isinstance(shape, pymunk.Circle):
            # Круг поворот-инвариантен
            return shape.radius
        angle = body.angle
        half_w = item.width / 2.0
        half_h = item.height / 2.0
        return half_w * abs(math.sin(angle)) + half_h * abs(math.cos(angle))

    @classmethod
    def _find_ground(cls, item):
        """Ищет опору под телом: сегментный запрос на 4px вниз от низа."""

        body = item._body
        bottom = body.position.y + cls._rotated_half_height(item)
        center_x = body.position.x
        hits = cls.SPACE.segment_query(
            (center_x, bottom - 1.0), (center_x, bottom + 4.0), 0, pymunk.ShapeFilter()
        )
        for hit in hits:
            hit_shape = hit[0]
            if hit_shape.sensor:
                continue
            ground_obj = cls._body_to_obj.get(hit_shape.body)
            if ground_obj is None or ground_obj is item:
                continue
            return ground_obj
        return None

    @classmethod
    def _snap_to_platform(cls, item, platform) -> None:
        """Поднимает тело, проникшее в платформу, на точную верхнюю кромку.

        Дельта-гравитация (space.gravity = 0) оставляет солверу равновесное
        проникновение (~5px при scale=1): зашаговый снос гасится bias-выталкиванием,
        и тело «залипает» на этой глубине. Подъём на кромку повторяет MTV-резолв
        старой PhysicSystem: рендер (_sync_from_body ниже по коду) всегда видит
        объект, стоящий ровно на грани. Только вверх — парящий объект не
        притягивается вниз.
        """
        body = item._body
        bottom = body.position.y + cls._rotated_half_height(item)

        # Опорой может быть и другое повёрнутое тело (труп на трупe) —
        # его верх тоже считаем с учётом поворота
        platform_body = platform._body
        top = platform_body.position.y - cls._rotated_half_height(platform)

        penetration = bottom - top
        if penetration > 1e-6:
            body.position = (body.position.x, body.position.y - penetration)
            PymunkSystem.SPACE.reindex_shapes_for_body(body)

    @classmethod
    def _update_grounding(cls) -> None:
        for item in list(cls.objects):
            if not getattr(item, "has_gravity", False) or getattr(item, "_body", None) is None:
                continue

            was_on_ground = item.is_on_ground
            platform = cls._find_ground(item)
            if platform is not None:
                if not item._shape.sensor:
                    cls._snap_to_platform(item, platform)
                if not was_on_ground:
                    item.is_on_ground = True
                    item.vel_y = 0.0
                    item.on_land(platform)
                    if hasattr(platform, "on_landed"):
                        platform.on_landed(item)
            else:
                item.is_on_ground = False

    @classmethod
    def _push_ratio(cls, item, other) -> float:
        """Доля выталкивания item от пересечения с other — обратная массам.

        STATIC/кинематика (Ground, Building) — 1.0: item выталкивается
        полностью, как до введения масс. Для динамической пары —
        M_other / (M_item + M_other): лёгкий объект получает большую долю
        и разлетается быстрее (ракетница массой 0.3 от шага игрока),
        тяжёлый сопротивляется (труп массой 10 почти не сдвигается за шаг).
        """
        other_body = getattr(other, "_body", None)
        if other_body is None or other_body.body_type != pymunk.Body.DYNAMIC:
            return 1.0
        m_item = getattr(item, "_mass", 1.0)
        m_other = getattr(other, "_mass", 1.0)
        total = m_item + m_other
        if total <= 0:
            return 1.0
        return m_other / total

    @classmethod
    def _push_other(cls, other, delta_x: float, delta_y: float) -> None:
        """Смещает «второго» участника выталкивания на свою долю.

        Двигаются только динамические тела (у static/kinematic доля равна
        нулю — их не сдвигает никто, кроме телепортов MoveMixin). Сеттеры
        x/y телепортируют тело и реиндексируют форму — как и для item.
        """
        if delta_x == 0.0 and delta_y == 0.0:
            return
        other_body = getattr(other, "_body", None)
        if other_body is None or other_body.body_type != pymunk.Body.DYNAMIC:
            return
        other.x += delta_x
        other.y += delta_y

    @classmethod
    def _float_bounds(cls, item) -> tuple[float, float, float, float]:
        """(left, top, right, bottom) тела во float — точнее pygame.Rect.

        Rect урезает координаты до int: дельта-коррекция по урезанному rect
        оставляла субпиксельный остаточный «врез» (до 1px), который каждый
        кадр выбрасывал объект обратно — зацикленное покачивание при упоре
        в стену и тряска камеры. Пересечения MTV считает по float-координатам
        body.position. Для повёрнутых тел (трупы) — world-AABB шейпа.
        """
        body = getattr(item, "_body", None)
        if body is None:
            rect = item.rect
            return float(rect.left), float(rect.top), float(rect.right), float(rect.bottom)
        center_x = body.position.x
        center_y = body.position.y
        half_w = item._width / 2.0
        half_h = item._height / 2.0
        sin_a = abs(math.sin(body.angle))
        if sin_a > 0.02:
            cos_a = abs(math.cos(body.angle))
            rot_w = half_w * cos_a + half_h * sin_a
            rot_h = half_w * sin_a + half_h * cos_a
            half_w, half_h = rot_w, rot_h
        return center_x - half_w, center_y - half_h, center_x + half_w, center_y + half_h

    @classmethod
    def _new_static_block(cls, item, dx: float, dy: float) -> bool:
        """Увеличит ли движение item на (dx, dy) его проникновение в статику.

        Блокеры — стены/пол/постройки (collision_response=STATIC: static и
        kinematic-тела). Скольжение ВДОЛЬ статики (глубина проникновения не
        растёт) блоком не считается — иначе объект, слегка лежащий в полу
        (у объектов без GravityMixin snap не работает), никогда нельзя было
        бы сдвинуть по горизонтали. А вот врезаться глубже нельзя: солвер
        между шагами загоняет тело на сотые доли в стену, и это транзитное
        проникновение не должно становиться отмазкой для долевого сдвига
        ещё глубже — отсюда раскачка «труп-стена-труп» и тряска камеры.
        """
        if dx == 0.0 and dy == 0.0:
            return False
        left, top, right, bottom = cls._float_bounds(item)
        n_left, n_top, n_right, n_bottom = left + dx, top + dy, right + dx, bottom + dy
        for collider in cls._visible_collision_objects:
            if collider is item:
                continue
            if not getattr(collider, "used_collision", False):
                continue
            if getattr(collider, "collision_response", None) != CollisionResponseTypes.STATIC:
                continue
            c_left, c_top, c_right, c_bottom = cls._float_bounds(collider)
            # Глубина проникновения в эту статику до и после движения
            # (минимум по осям пересечения; <= 0 — касания нет).
            cur_depth = min(
                min(right - c_left, c_right - left), min(bottom - c_top, c_bottom - top)
            )
            new_depth = min(
                min(n_right - c_left, c_right - n_left), min(n_bottom - c_top, c_bottom - n_top)
            )
            if cur_depth <= 0.0:
                if new_depth > 0.0:
                    return True
            elif new_depth > cur_depth + 1e-6:
                return True
        return False

    @classmethod
    def _resolve_penetrations(cls) -> None:
        """Мгновенный MTV-выталкив проникших объектов — семантика старой
        PhysicSystem.apply_collision.

        MoveMixin телепортирует объекты (сеттер x/y двигает тело), а солвер
        выталкивает из чужой геометрии только постепенно (bias-скорость ~10%
        проникновения за шаг): пока игрок двигается в блок, проникновение
        растёт до десятков пикселей, и выталкивание видно лишь после остановки.
        Старая система каждый тик выталкивала объект по оси минимального
        проникновения — этот проход повторяет её поведение:

        - выталкиваются только PUSH-объекты с включённой коллизией
          (игрок, зомби, сброшенное оружие);
        - STATIC и кинематика (Ground, Building) не двигаются — их достигают
          телепортом, как и раньше;
        - IGNORE (пули, Plane) не выталкиваются — их столкновения обслуживают
          события on_touched;
        - объект, входящий в collision_ignore_list другого, не выталкивается;
        - смещение делится между парой динамических тел обратно массам
          (_push_ratio/_push_other): тяжёлый объект выталкивается на малую
          долю пересечения и упирается, лёгкий — разлетается почти полностью.
          Вращающиеся тела (трупы) больше не пропускаются: пересечение
          считается по float-границам world-AABB шейпа (_float_bounds), а
          дельта-выталкивание вместо полного телепорта не раскачивает
          лежащий труп.
        - доля «второго» тела гасится, если врезает его в статику
          (_new_static_block): полное выталкивание берёт на себя первое тело,
          поэтому протолкнуть объект в стену/пол/постройку невозможно.

        Вызывается после _sync_from_body: _x/_y (и rect) к этому моменту
        совпадают с позициями тел, а сдвиг через сеттер x/y сразу обновляет
        тело и реиндексирует форму.
        """
        push = CollisionResponseTypes.PUSH
        ignore = CollisionResponseTypes.IGNORE
        for item in cls._visible_collision_objects:
            if getattr(item, "collision_response", None) != push:
                continue
            if not getattr(item, "used_collision", False):
                continue
            other = cls.check_collision(
                item.rect, [item, *getattr(item, "collision_ignore_list", [])]
            )
            if other is None or other.collision_response == ignore:
                continue
            if item in other.collision_ignore_list:
                continue

            # Пересечение считаем во float по позициям тел: pygame.Rect урезает
            # координаты до int, и коррекция по урезанному rect оставляла
            # субпиксельный остаточный врез — объект «дрожал» в упоре со стеной.
            left1, top1, right1, bottom1 = cls._float_bounds(item)
            left2, top2, right2, bottom2 = cls._float_bounds(other)
            overlap_x = min(right1 - left2, right2 - left1)
            overlap_y = min(bottom1 - top2, bottom2 - top1)
            # Доля выталкивания item от пересечения — обратная массе:
            # лёгкий объект разлетается быстрее, тяжёлый упирается (см. _push_ratio).
            # Для пары динамических тел смещение делится между ними
            # пропорционально массам, поэтому игрок «проталкивает» тяжёлый
            # труп медленно, а лёгкую ракетницу — быстро; статика/кинематика
            # получают ratio=1.0 (полный выталкив, как до введения масс).
            ratio = cls._push_ratio(item, other)
            horizontal = overlap_x < overlap_y
            if horizontal:
                # Выталкиваем по X
                sign = -1.0 if (left1 + right1) * 0.5 < (left2 + right2) * 0.5 else 1.0
                item_dx, item_dy = sign * overlap_x * ratio, 0.0
                other_dx, other_dy = -sign * overlap_x * (1.0 - ratio), 0.0
            else:
                # Выталкиваем по Y
                sign = -1.0 if (top1 + bottom1) * 0.5 < (top2 + bottom2) * 0.5 else 1.0
                item_dx, item_dy = 0.0, sign * overlap_y * ratio
                other_dx, other_dy = 0.0, -sign * overlap_y * (1.0 - ratio)
            # Массовое деление работает только когда оба тела свободны в
            # свою сторону: если доля «второго» врезает его в статику, он
            # остаётся на месте, а полное выталкивание берёт на себя первое
            # тело (иначе объекты телепортировались в стены и каждый кадр
            # выталкивались обратно — видимое врезание и тряска камеры).
            if other_dx != 0.0 or other_dy != 0.0:
                if cls._new_static_block(other, other_dx, other_dy):
                    if horizontal:
                        item_dx, item_dy = sign * overlap_x, 0.0
                    else:
                        item_dx, item_dy = 0.0, sign * overlap_y
                    other_dx, other_dy = 0.0, 0.0
                elif cls._new_static_block(item, item_dx, item_dy):
                    if horizontal:
                        item_dx, item_dy = 0.0, 0.0
                        other_dx, other_dy = -sign * overlap_x, 0.0
                    else:
                        item_dx, item_dy = 0.0, 0.0
                        other_dx, other_dy = 0.0, -sign * overlap_y
            if item_dx != 0.0:
                item.x += item_dx
            if item_dy != 0.0:
                item.y += item_dy
            cls._push_other(other, other_dx, other_dy)

    @classmethod
    def update(cls, dt: float = 1.0):
        cls._accumulator += dt
        steps = 0
        while cls._accumulator >= cls.STEP and steps < cls.MAX_STEPS_PER_FRAME:
            cls._apply_gravity()
            cls._in_step = True
            cls.SPACE.step(cls.STEP)
            cls._in_step = False
            cls._accumulator -= cls.STEP
            steps += 1
        if cls._accumulator >= cls.STEP:
            cls._accumulator = 0.0

        while cls._pending_remove:
            item = cls._pending_remove.pop(0)
            cls.SPACE.remove(item._body, item._shape)

        cls._update_grounding()

        for item in cls.objects:
            item._sync_from_body()

        cls._resolve_penetrations()

        return super().update(dt)
