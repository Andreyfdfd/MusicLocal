from dataclasses import dataclass
from .timeline import ease


@dataclass(frozen=True)
class TransitionFrame:
    position: float
    rotation: float
    progress: float


class RecapTransition:

    def __init__(self):
        self.before = None
        self.after = None
        self.direction = 1

    def prepare(self, before, after, direction=1):
        if direction not in (-1, 1):
            raise ValueError("Invalid direction")

        # Keep independent snapshots.
        self.before = before.copy()
        self.after = after.copy()
        self.direction = direction

    def frame(self, progress, width, radius):
        progress = ease(progress)

        position = (
            width + radius
            - (width + radius*2)*progress
        )

        if self.direction == -1:
            position = width-position

        return TransitionFrame(
            position=position,
            rotation=-360*progress*self.direction,
            progress=progress
        )

    def clear(self):
        self.before = None
        self.after = None
