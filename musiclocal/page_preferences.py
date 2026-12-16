"""Safe persistence of top-level Lunar destinations."""
ROOTS = frozenset(("show_home", "show_library", "show_artists", "show_genres", "show_albums", "show_favorites", "show_history", "show_playlists", "show_yearly_recap", "show_search", "show_settings"))
def safe_route(name):
    if name == "search_now":
        return "show_search"
    return name if isinstance(name, str) and name in ROOTS else "show_home"
def saved_route(settings):
    return safe_route(settings.get("last_lunar_page")) if settings.get("restore_page", False) else "show_home"
def remember(window):
    nav = getattr(window, "_lunar_navigation", None)
    if nav is None:
        return
    routes = nav.stack.routes
    window.settings["last_lunar_page"] = safe_route(routes[1].name if len(routes) > 1 else routes[0].name)
def restore(window):
    nav = getattr(window, "_lunar_navigation", None)
    if nav is None or nav.stack.current.name != "show_home" or not window._lunar:
        return
    name = saved_route(window.settings)
    if name != "show_home":
        getattr(window, name)()
