from game.core.components.phisics.collision.collision_mixin import CollisionMixin
from game.models.envirements.envirement import Envirement


class Ground(Envirement, CollisionMixin):
    """Простой класс земли"""

    def __init__(self, z_index=1, **kwargs):
        super().__init__(**kwargs)
        self.z_index = z_index

    @property
    def top(self):
        return self.rect.top
