class RecapPortraitEffects:

    EFFECTS = (
        "quiet_wave",
        "golden_rays",
        "distant_stars",
        "thinking_cat",
        "digital_orbit"
    )

    def __init__(self):
        self.renderers = {}

    def register(self, name, renderer):
        if not callable(renderer):
            raise TypeError("Invalid effect")

        self.renderers[name] = renderer

    def render(self, name, *args, **kwargs):
        renderer = self.renderers.get(name)

        if renderer is not None:
            return renderer(*args, **kwargs)
