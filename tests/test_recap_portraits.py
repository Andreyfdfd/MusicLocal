
import unittest
from musiclocal.recap_portraits import (
    choose_portrait,
    load_catalog,
    alias_index,
    normalize_artist
)


class PortraitTests(unittest.TestCase):

    def test_all_aliases(self):
        catalog, _, _ = load_catalog()
        index = alias_index(catalog)

        for portrait in catalog["portraits"]:
            for alias in portrait["aliases"]:
                self.assertEqual(
                    index[normalize_artist(alias)],
                    portrait["id"]
                )

    def test_letov_grouping(self):
        result = choose_portrait(
            {
                "Егор Летов": 1200000,
                "Гражданская Оборона": 1200000,
                "Other Artist": 2000000
            },
            {"punk": 4400000},
            4400000
        )

        self.assertEqual(result["id"], "letov")
        self.assertEqual(
            result["listened_ms"], 2400000
        )

    def test_all_special_portraits(self):
        catalog, _, _ = load_catalog()

        for portrait in catalog["portraits"]:
            result = choose_portrait(
                {portrait["aliases"][0]: 3600000},
                {},
                3600000
            )

            self.assertEqual(
                result["id"], portrait["id"]
            )

    def test_ambiguous_alias(self):
        result = choose_portrait(
            {"ГО": 3600000},
            {"rock": 3600000},
            3600000
        )

        self.assertFalse(result["special"])

    def test_not_first_place(self):
        result = choose_portrait(
            {
                "Егор Летов": 2000000,
                "Other Artist": 4000000
            },
            {"rock": 6000000},
            6000000
        )

        self.assertFalse(result["special"])

    def test_minimum_duration(self):
        result = choose_portrait(
            {"Егор Летов": 1000},
            {},
            1000
        )

        self.assertEqual(
            result["id"], "small_history"
        )

    def test_genre(self):
        result = choose_portrait(
            {"Artist": 3600000},
            {"metal": 3600000},
            3600000
        )

        self.assertEqual(result["id"], "metal")

    def test_repeat(self):
        result = choose_portrait(
            {"Artist": 3600000},
            {"rock": 3600000},
            3600000,
            top_track_ms=1500000,
            top_track_sessions=10
        )

        self.assertEqual(result["id"], "repeat")

    def test_empty(self):
        result = choose_portrait({}, {}, 0)

        self.assertEqual(
            result["id"], "small_history"
        )

    def test_variety(self):
        result = choose_portrait(
            {"Artist": 4000000},
            {
                "rock": 1000000,
                "metal": 1000000,
                "folk": 1000000,
                "pop": 1000000
            },
            4000000
        )

        self.assertEqual(result["id"], "variety")


if __name__ == "__main__":
    unittest.main(verbosity=2)
