from game.core.components.physics.jump import JumpMixin
from game.models.entities.enemy.enemy import Enemy


class Zombie(Enemy, JumpMixin):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.fraction = "zombie"
        self.destroy_after_dead = False

    def on_died(self):
        res = super().on_died()
        self.play_sound("died")
        return res

    def on_move(self):
        res = super().on_move()
        self.play_sound("move")
        return res
