import random

from game.models.items.weapons.weapon import Weapon
from game.models.shoot.poison.poison import Poison


class PoisonGun(Weapon):
    def __init__(self, expiration_time=1000, **kwargs):
        super().__init__(**kwargs)
        self.expiration_time = expiration_time

    def attack(self) -> bool:
        if self.can_attack():
            Poison(
                x=self.x + (-50 if self.direction == "left" else self.width),
                y=self.y + random.randint(-10, 10),
                direction=self.direction,
                height=2,
                width=40,
                damage=self.damage,
                initializer=self.entity,
                expiration_time=3,
                color="#006400",
                speed=1500,
            )

        return super().attack()
