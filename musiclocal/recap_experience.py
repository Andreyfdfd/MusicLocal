"""Independent Lunar Recap Cinematic controller.

Not connected to the legacy UI until all scenes
and integration tests are ready.
"""

from .recap_cinematic.timeline import RecapTimeline
from .recap_cinematic.transition import RecapTransition
from .recap_cinematic.assets import RecapAssets
from .recap_cinematic.renderer import RecapSceneRenderer
from .recap_cinematic.portrait_effects import (
    RecapPortraitEffects
)
from .recap_cinematic.scenes import SCENES


class RecapExperience:

    def __init__(self, motion="full"):
        self.scenes = SCENES
        self.timeline = RecapTimeline(
            len(SCENES), motion
        )

        self.transition = RecapTransition()
        self.assets = RecapAssets()

        self.renderer = RecapSceneRenderer(
            self.assets
        )

        self.effects = RecapPortraitEffects()

        self.data = {}

    @property
    def current_scene(self):
        return self.scenes[self.timeline.index]

    def load(self, data):
        self.data = data or {}
        self.transition.clear()
        return self.timeline.begin()

    def close(self):
        self.timeline.cancel()
        self.transition.clear()
        self.assets.clear()
