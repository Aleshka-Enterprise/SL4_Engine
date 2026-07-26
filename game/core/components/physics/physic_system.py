from typing import TYPE_CHECKING, List, Optional

import pygame
from game.core.components.physics.collision.collision_types import CollisionResponseTypes
from game.core.storage import storage
from game.core.components.base.base_system import BaseSystem

if TYPE_CHECKING:
    from game.core.components.physics.collision.collision_mixin import CollisionMixin
    from game.core.components.physics.gravity.gravity_mixin import GravityMixin


class PhysicSystem(BaseSystem):
    _visible_gravity_objects: List[GravityMixin] = []
    _visible_collision_objects: List[CollisionMixin] = []
    _visible_object_list: List[GravityMixin | GravityMixin] = []

    @classmethod
    def update_visible_objects(cls, visible_objects) -> None:
        cls._visible_object_list = [
            elem for elem in cls.objects if elem in visible_objects
        ]
        cls._visible_gravity_objects = [
            elem for elem in cls._visible_object_list if getattr(elem, "has_gravity", False)
        ]
        cls._visible_collision_objects = [
            elem for elem in cls._visible_object_list if getattr(elem, "has_collision", False)
        ]
    
    @classmethod
    def on_change_objects_list(cls, action, item) -> None:
        cls.update_visible_objects(storage.render_objects_list)
        return super().on_change_objects_list(action, item)

    @classmethod
    def check_collision(cls, rect: pygame.Rect, ignore_list=None, collisionTypes: Optional[List[CollisionResponseTypes]] = None) -> None | CollisionMixin:
        """Проверка столкновения"""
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

    @classmethod
    def apply_gravity(cls, dt: float) -> None:
        """Применение гравитации"""
        for obj in cls._visible_gravity_objects:
            obj.vel_y += obj.gravity * dt
            obj.y += obj.vel_y * dt

            landing_platform = None
            min_penetration = float("inf")

            collision_object = cls.check_collision(obj.rect, [obj], [CollisionResponseTypes.STATIC, CollisionResponseTypes.PUSH])

            if collision_object:
                if obj.y > collision_object.y:
                    if hasattr(collision_object, "vel_y"):
                        obj.vel_y = collision_object.vel_y
                    else:
                        obj.vel_y = 0
                else:
                    penetration = obj.y - collision_object.y
                    if penetration < min_penetration:
                        min_penetration = penetration
                        landing_platform = collision_object

            if landing_platform:
                obj.y = landing_platform.rect.top - obj.height
                obj.is_on_ground = True
                obj.vel_y = 0
                obj.on_land(landing_platform)
                landing_platform.on_landed(obj)
            else:
                obj.is_on_ground = False

    @classmethod
    def apply_collision(cls, dt: float = 1.0) -> None:
        """Проверяет и принимает коллизию"""
        for obj in cls._visible_collision_objects:
            collision_object = cls.check_collision(obj.rect, [obj, *obj.collision_ignore_list])
            if collision_object:
                obj.on_collision(collision_object)

                if collision_object.collision_response == CollisionResponseTypes.IGNORE:
                    continue

                if (
                    obj.collision_response == CollisionResponseTypes.PUSH
                    and obj not in collision_object.collision_ignore_list
                ):
                    overlap_x = min(
                        obj.rect.right - collision_object.rect.left,
                        collision_object.rect.right - obj.rect.left,
                    )
                    overlap_y = min(
                        obj.rect.bottom - collision_object.rect.top,
                        collision_object.rect.bottom - obj.rect.top,
                    )
                    if overlap_x < overlap_y:
                        # Выталкиваем по X
                        if obj.rect.centerx < collision_object.rect.centerx:
                            obj.x = collision_object.rect.left - obj.width
                        else:
                            obj.x = collision_object.rect.right
                    else:
                        # Выталкиваем по Y
                        if obj.rect.centery < collision_object.rect.centery:
                            obj.y = collision_object.rect.top - obj.height
                        else:
                            obj.y = collision_object.rect.bottom

    @classmethod
    def update(cls, dt: float = 1.0) -> None:
        res = super().update(dt)
        cls.apply_collision(dt)
        cls.apply_gravity(dt)
        return res