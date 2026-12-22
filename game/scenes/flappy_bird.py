import random

from game.core.components.audio.audio_mixin import AudioMixin
from game.core.components.gameplay.event.event_mixin import EventMixin
from game.core.components.system_manager import SystemManager
from game.core.components.utils.timer.timer_mixin import TimerMixin
from game.models.entities.plane.plane import Plane
from game.models.enviroments.building.building import Building
from game.models.enviroments.ground.ground import Ground
from game.models.system_objects.background.background import BackgroundLayer
from game.models.text.counter.counter import Counter
from game.settings import DISPLAY, KEYS
from game.utils.types import Event, EventState


class FlappyBird(TimerMixin, AudioMixin, EventMixin):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.play_sound("soundtrack", loops=-1)
        BackgroundLayer(
            x=0, y=0, height=DISPLAY.HEIGHT, width=DISPLAY.WIDTH, state="startscreen", z_index=9999
        )
        self.event_listener = [
            Event(KEYS.JUMP, EventState.KEY_DOWN, lambda dt: self.restart_scene()),
        ]
        self.record = 0

    def run(self) -> None:
        self.player = Plane(width=190, height=100, y=200, x=200, on_died=self.on_plane_dead)
        self.player.jump()
        self.ground = Ground(width=2000, height=500, y=640, z_index=10, color="#009600")
        self.counter = Counter(
            font_name="flappy-font.ttf",
            text="asdsad",
            x=700,
            y=40,
            width=100,
            height=100,
            color="#FFFFFF",
            font_size=50,
        )
        BackgroundLayer(x=0, y=0, height=DISPLAY.HEIGHT - 150, width=DISPLAY.WIDTH, z_index=1)
        self.add_pipes_timer = self.add_timer(
            self.generate_buildings, seconds=1.5, loop=True, call_immediately=True
        )

        self.event_listener = [
            Event(KEYS.MENU, EventState.KEY_DOWN, lambda dt: self.toggle_stop_game(), False),
        ]

    def __display_game_over(self):
        BackgroundLayer(
            x=0,
            y=0,
            height=DISPLAY.HEIGHT + 100,
            width=DISPLAY.WIDTH,
            state="game_over",
            z_index=9999,
        )

    def on_plane_dead(self, *args, **kwargs):
        Building.is_movement_enabled = False
        self.event_listener = [
            Event(KEYS.JUMP, EventState.KEY_DOWN, lambda dt: self.restart_scene(dt)),
        ]
        self.add_timer(
            self.__display_game_over,
            seconds=3,
        )

    def on_building_passed(self):
        self.counter.score += 1
        self.play_sound("point")

        if self.counter.score > self.record:
            self.counter.text_color = "yellow"
            self.record = self.counter.score

    def restart_scene(self, dt=None):
        SystemManager.destroy_all()
        Building.is_movement_enabled = True
        self.run()

    def generate_buildings(self) -> None:
        if not self.player.is_alive:
            self.add_pipes_timer.delete_timer()
            return

        random_number = random.randint(0, 400)

        for i in range(2):
            building = Building(
                width=100,
                height=500 + random_number if i == 1 else 1000,
                x=2200,
                y=-500 if i == 1 else random_number + 200,
                speed=600,
                destroy_on_render_exit=True,
                player=self.player,
                padding=(115, 140, 85, 140),
                flip_y=(i == 1),
            )

            if i == 1:
                building.on_passed = self.on_building_passed
