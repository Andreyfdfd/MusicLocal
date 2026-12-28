"""Independent visual preferences; no profile writes."""
def enabled(widget, key):
    window = widget.window()
    settings = getattr(window, "settings", {})
    return settings.get(key, True) is not False

def apply_visual_preferences(window):
    from .lunar_flow import LunarHero
    from .lunar_cat import CatIllustration
    from .lunar_cat_live import LiveLunarCat
    mode = window._lunar_motion
    if mode != "full":
        from .motion import Channel
        for channel in window.findChildren(Channel):
            channel.settle()
    for hero in window.findChildren(LunarHero):
        hero.set_motion(mode)
    for cat in window.findChildren(CatIllustration):
        cat.set_motion(mode)
        if isinstance(cat, LiveLunarCat) and not enabled(cat, "lunar_cat_interaction"):
            cat.reaction_clicks.clear()
            cat.reaction_mood = "idle"
            cat.reaction_until = 0.0
            cat.update()
    interaction = getattr(window, "_lunar_interaction", None)
    if interaction is not None:
        if not enabled(window, "lunar_touch_effects") or mode == "off":
            interaction.touch.clear()
        interaction.refresh()
    window._update_ambient_background()
