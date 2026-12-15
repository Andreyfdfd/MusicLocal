from .scenes import SCENES


class RecapSceneRenderer:

    def __init__(self, assets):
        self.assets = assets
        self.renderers = {}

    def register(self, scene_id, renderer):
        if scene_id not in {
            scene.id for scene in SCENES
        }:
            raise KeyError(scene_id)

        if not callable(renderer):
            raise TypeError("Renderer must be callable")

        self.renderers[scene_id] = renderer

    @property
    def complete(self):
        return all(
            scene.id in self.renderers
            for scene in SCENES
        )

    def render(self, scene_id, painter, rect,
               data, progress):

        renderer = self.renderers.get(scene_id)

        if renderer is None:
            raise NotImplementedError(scene_id)

        painter.save()

        try:
            painter.setClipRect(rect)

            renderer(
                painter, rect, data,
                progress, self.assets
            )

        finally:
            painter.restore()
