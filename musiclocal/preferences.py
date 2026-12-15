"""Shared Lunar preference schema."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Preference:
    default: Any
    choices: tuple = ()

    def valid(self,value):
        if type(value) is not type(self.default):
            return False

        return not self.choices or value in self.choices


SCHEMA = {
    "language": Preference("ru",("ru","en")),

    "lunar_motion": Preference(
        "full",("full","reduced","off")
    ),

    "lunar_waves": Preference(True),
    "lunar_stardust": Preference(True),
    "lunar_touch_effects": Preference(True),
    "lunar_cat_animation": Preference(True),
    "lunar_cat_interaction": Preference(True),

    "restore_queue": Preference(True),
    "restore_position": Preference(True),
    "restore_page": Preference(False),
    "autoplay_on_start": Preference(False),

    "check_updates_on_start": Preference(True),
    "update_channel": Preference(
        "stable",("stable",)
    ),

    "recap_auto_advance": Preference(False),

    "keyboard_shortcuts": Preference(True)
}


def defaults():
    return {
        key:spec.default
        for key,spec in SCHEMA.items()
    }


def normalize(data):
    result = dict(data or {})

    for key,spec in SCHEMA.items():
        value = result.get(key,spec.default)

        result[key] = (
            value if spec.valid(value)
            else spec.default
        )

    return result


class Preferences:
    """Uses the existing profile dictionary."""

    def __init__(self,data):
        if not isinstance(data,dict):
            raise TypeError("Expected settings dictionary")

        self.data = data
        self.data.update(normalize(data))

        self._listeners = []

    def get(self,key):
        if key not in SCHEMA:
            raise KeyError(key)

        spec = SCHEMA[key]
        value = self.data.get(key,spec.default)

        return (
            value if spec.valid(value)
            else spec.default
        )

    def set(self,key,value):
        if key not in SCHEMA:
            raise KeyError(key)

        if not SCHEMA[key].valid(value):
            raise ValueError(
                "Invalid preference: "+key
            )

        if self.get(key) == value:
            return False

        self.data[key] = value

        for callback in tuple(self._listeners):
            callback(key,value)

        return True

    def subscribe(self,callback):
        if not callable(callback):
            raise TypeError("Expected callback")

        if callback not in self._listeners:
            self._listeners.append(callback)

        def unsubscribe():
            if callback in self._listeners:
                self._listeners.remove(callback)

        return unsubscribe

    def reset(self,keys=None):
        keys = tuple(
            SCHEMA if keys is None else keys
        )

        for key in keys:
            if key not in SCHEMA:
                raise KeyError(key)

        for key in keys:
            self.set(key,SCHEMA[key].default)

    def snapshot(self):
        return {
            key:self.get(key)
            for key in SCHEMA
        }
