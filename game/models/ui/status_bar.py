from typing import Any, Literal

from game.core.components.render.render_mixin import RenderMixin
from game.core.components.render.render_types import RenderCommand, RenderType
from pygame import Rect


class StatusBar(RenderMixin):
    def __init__(
        self,
        target: Any,
        current_attr: Literal["hp", "energy"],
        max_value: float,
        color: str = "#e74c3c",
        bg_color: str = "#2c3e50",
        border_color: str = "#ecf0f1",
        width: int = 200,
        height: int = 16,
        **kwargs,
    ):
        kwargs.setdefault("position", "window")
        kwargs.setdefault("z_index", 1000)
        kwargs.setdefault("ignore_render_check", True)
        super().__init__(width=width, height=height, **kwargs)

        self.target = target
        self.current_attr = current_attr
        self.max_value = max_value
        self.bar_color = color
        self.bg_color = bg_color
        self.border_color = border_color

    def _get_current(self) -> float:
        value = getattr(self.target, self.current_attr)

        if callable(value):
            return float(value())
        return float(value)

    def prepare_to_render(self, camera):
        current = max(0.0, min(self._get_current(), self.max_value))
        ratio = current / self.max_value if self.max_value > 0 else 0.0

        bg_rect = Rect(self.x, self.y, self.width, self.height)

        fill_width = int(self.width * ratio)
        fill_rect = Rect(self.x, self.y, fill_width, self.height)

        commands = [
            RenderCommand(type=RenderType.RECT, data={"color": self.bg_color, "rect": bg_rect}),
            RenderCommand(type=RenderType.RECT, data={"color": self.bar_color, "rect": fill_rect}),
        ]

        if self.border_color:
            commands.append(
                RenderCommand(
                    type=RenderType.RECT,
                    data={"color": self.border_color, "rect": bg_rect, "width": 2},
                )
            )

        return commands