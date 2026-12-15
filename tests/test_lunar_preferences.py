import json
import tempfile
import unittest

from pathlib import Path
from string import Formatter

from musiclocal.preferences import (
    SCHEMA,Preferences,defaults,normalize
)

from musiclocal.localization import (
    Localization,RU,EN
)

from musiclocal.settings import (
    load_settings,save_settings
)


class PreferencesTests(unittest.TestCase):

    def test_defaults(self):
        values = defaults()

        self.assertEqual(values["language"],"ru")
        self.assertEqual(values["lunar_motion"],"full")
        self.assertFalse(values["autoplay_on_start"])
        self.assertTrue(values["check_updates_on_start"])

    def test_preserve_existing_profile(self):
        old = {
            "music_folder":"E:/Music",
            "volume":37,
            "shuffle":True,
            "last_track_rel":"Album/song.flac",
            "last_position_ms":12345,
            "future_field":{"version":9}
        }

        result = normalize(old)

        for key,value in old.items():
            self.assertEqual(result[key],value)

    def test_invalid_values(self):
        values = normalize({
            "language":"unknown",
            "lunar_motion":False,
            "restore_queue":"false",
            "update_channel":"nightly"
        })

        self.assertEqual(values["language"],"ru")
        self.assertEqual(values["lunar_motion"],"full")
        self.assertIs(values["restore_queue"],True)
        self.assertEqual(values["update_channel"],"stable")

    def test_shared_dictionary(self):
        data = {"volume":47}

        preferences = Preferences(data)

        preferences.set("language","en")

        self.assertEqual(data["language"],"en")
        self.assertEqual(data["volume"],47)

    def test_change_notifications(self):
        p = Preferences({})
        events = []

        unsubscribe = p.subscribe(
            lambda key,value:events.append((key,value))
        )

        self.assertTrue(p.set("language","en"))
        self.assertFalse(p.set("language","en"))

        self.assertEqual(events,[("language","en")])

        unsubscribe()

        p.set("language","ru")

        self.assertEqual(len(events),1)

    def test_reject_invalid_updates(self):
        p = Preferences({})

        with self.assertRaises(ValueError):
            p.set("language","de")

        with self.assertRaises(ValueError):
            p.set("restore_queue",1)

        with self.assertRaises(KeyError):
            p.set("missing_key",True)

    def test_reset(self):
        p = Preferences({"volume":22})

        p.set("language","en")
        p.set("lunar_motion","off")

        p.reset(["language"])

        self.assertEqual(p.get("language"),"ru")
        self.assertEqual(p.get("lunar_motion"),"off")

        p.reset()

        self.assertEqual(p.snapshot(),defaults())
        self.assertEqual(p.data["volume"],22)

    def test_runtime_language_switch(self):
        p = Preferences({})
        language = Localization(p)

        events = []
        language.subscribe(events.append)

        self.assertEqual(
            language.tr("nav.home"),"Главная"
        )

        language.set_language("en")

        self.assertEqual(
            language.tr("nav.home"),"Home"
        )

        self.assertEqual(events,["en"])

    def test_catalog_parity(self):
        self.assertEqual(set(RU),set(EN))

        for key in RU:
            def fields(value):
                return {
                    name for _,name,_,_
                    in Formatter().parse(value)
                    if name is not None
                }

            self.assertEqual(
                fields(RU[key]),fields(EN[key]),key
            )

    def test_translation_formatting(self):
        language = Localization(
            Preferences({"language":"en"})
        )

        self.assertEqual(
            language.tr(
                "updates.available",version="2.1.0"
            ),
            "Version 2.1.0 is available"
        )

        self.assertEqual(
            language.tr("unknown.key"),"unknown.key"
        )

    def test_old_profile_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"settings.json"

            old = {
                "volume":33,
                "music_folder":"E:/Music",
                "last_position_ms":9200,
                "custom_data":{"test":True}
            }

            path.write_text(
                json.dumps(old),encoding="utf-8"
            )

            result = load_settings(path)

            for key,value in old.items():
                self.assertEqual(result[key],value)

            self.assertEqual(result["language"],"ru")

            p = Preferences(result)
            p.set("language","en")

            save_settings(path,result)

            restored = load_settings(path)

            self.assertEqual(restored["language"],"en")
            self.assertEqual(restored["volume"],33)
            self.assertEqual(
                restored["custom_data"],{"test":True}
            )

    def test_missing_and_corrupt_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"settings.json"

            self.assertEqual(
                load_settings(path)["language"],"ru"
            )

            path.write_text(
                "invalid json",encoding="utf-8"
            )

            self.assertEqual(
                load_settings(path)["language"],"ru"
            )


if __name__ == "__main__":
    unittest.main()
