import unittest
from types import SimpleNamespace as NS
from musiclocal.page_preferences import safe_route, saved_route, remember, restore
class PagePreferencesTests(unittest.TestCase):
    def test_allowlist(self):
        for value in (None, [], "close", "show_album"):
            self.assertEqual(safe_route(value), "show_home")
        self.assertEqual(safe_route("search_now"), "show_search")
    def test_disabled(self):
        self.assertEqual(saved_route({"last_lunar_page":"show_settings"}), "show_home")
    def test_enabled(self):
        self.assertEqual(saved_route({"restore_page":True,"last_lunar_page":"show_settings"}), "show_settings")
    def test_nested(self):
        w=NS(settings={}, _lunar_navigation=NS(stack=NS(routes=[NS(name="show_home"),NS(name="show_albums"),NS(name="show_album")])))
        remember(w)
        self.assertEqual(w.settings["last_lunar_page"], "show_albums")
    def test_restore(self):
        calls=[]
        w=NS(settings={"restore_page":True,"last_lunar_page":"show_settings"},_lunar=True,_lunar_navigation=NS(stack=NS(current=NS(name="show_home"))),show_settings=lambda:calls.append(1))
        restore(w)
        self.assertEqual(calls,[1])
        w._lunar_navigation.stack.current.name="show_library"
        restore(w)
        self.assertEqual(calls,[1])
