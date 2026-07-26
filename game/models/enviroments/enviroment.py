from game.core.components.render import AnimationMixin
from game.core.storage import storage


class Enviroment(AnimationMixin):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        storage.grounds.append(self)
