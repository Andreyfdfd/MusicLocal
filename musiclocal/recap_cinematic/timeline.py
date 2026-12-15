from dataclasses import dataclass
from enum import Enum


class Phase(Enum):
    IDLE = "idle"
    TRANSITION = "transition"
    INTRO = "intro"
    READY = "ready"


@dataclass(frozen=True)
class Timing:
    transition: int
    graphics: int
    content: int
    pause: int
    controls: int

    @property
    def intro(self):
        return (
            self.graphics + self.content
            + self.pause + self.controls
        )


TIMINGS = {
    "full": Timing(1800, 2000, 2000, 1000, 300),
    "reduced": Timing(0, 150, 200, 0, 100),
    "off": Timing(0, 0, 0, 0, 0),
}


def ease(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


class RecapTimeline:

    def __init__(self, count=13, motion="full"):
        if count < 1:
            raise ValueError("Invalid scene count")

        self.count = count
        self.index = 0
        self.pending = None
        self.phase = Phase.IDLE
        self.generation = 0
        self.set_motion(motion)

    @property
    def ready(self):
        return self.phase is Phase.READY

    @property
    def timing(self):
        return TIMINGS[self.motion]

    def set_motion(self, mode):
        if mode not in TIMINGS:
            raise ValueError("Invalid motion mode")

        self.motion = mode

    def begin(self, index=0):
        if not 0 <= index < self.count:
            raise IndexError(index)

        self.generation += 1
        self.index = index
        self.pending = None
        self.phase = Phase.INTRO

        return self.generation

    def navigate(self, direction):
        if not self.ready:
            return None

        if direction not in (-1, 1):
            raise ValueError("Invalid direction")

        target = self.index + direction

        if not 0 <= target < self.count:
            return None

        self.generation += 1
        self.pending = target
        self.phase = Phase.TRANSITION

        return self.generation

    def finish_transition(self, token):
        if (
            token != self.generation
            or self.phase is not Phase.TRANSITION
        ):
            return False

        self.index = self.pending
        self.pending = None
        self.phase = Phase.INTRO

        return True

    def finish_intro(self, token):
        if (
            token != self.generation
            or self.phase is not Phase.INTRO
        ):
            return False

        self.phase = Phase.READY
        return True

    def cancel(self):
        self.generation += 1
        self.pending = None
        self.phase = Phase.IDLE

    def progress(self, elapsed_ms):
        timing = self.timing

        def segment(start, duration):
            if duration <= 0:
                return float(elapsed_ms >= start)

            return ease(
                (elapsed_ms-start)/duration
            )

        return {
            "graphics": segment(
                0, timing.graphics
            ),
            "content": segment(
                timing.graphics,
                timing.content
            ),
            "controls": segment(
                timing.graphics
                + timing.content
                + timing.pause,
                timing.controls
            )
        }
