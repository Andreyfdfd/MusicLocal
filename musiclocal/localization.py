"""Lightweight runtime localization for Lunar."""

from .preferences import Preferences


LANGUAGES = {
    "ru": "Русский",
    "en": "English"
}


RU = {
    "nav.home": "Главная",
    "nav.tracks": "Композиции",
    "nav.albums": "Альбомы",
    "nav.artists": "Исполнители",
    "nav.genres": "Жанры",
    "nav.favorites": "Избранное",
    "nav.playlists": "Плейлисты",
    "nav.history": "История",
    "nav.search": "Поиск",
    "nav.recap": "Итоги года",
    "nav.settings": "Настройки",

    "settings.title": "Настройки",
    "settings.subtitle":
        "Твоя музыка. Твоё пространство.",

    "settings.general": "Основные",
    "settings.appearance": "Оформление",
    "settings.playback": "Воспроизведение",
    "settings.library": "Медиатека",
    "settings.updates": "Обновления",
    "settings.controls": "Управление",
    "settings.about": "О приложении",

    "settings.language": "Язык приложения",
    "settings.language_hint": "Применяется сразу",

    "settings.motion": "Интенсивность анимаций",
    "settings.motion.full": "Полная",
    "settings.motion.reduced": "Уменьшенная",
    "settings.motion.off": "Выключена",

    "settings.waves": "Фоновые волны",
    "settings.stardust": "Падающие звёзды",
    "settings.touch": "Эффекты нажатий",
    "settings.cat_animation": "Анимация Lunar Cat",
    "settings.cat_interaction":
        "Реакции Lunar Cat на нажатия",

    "settings.restore_queue":
        "Восстанавливать последнюю очередь",
    "settings.restore_position":
        "Запоминать позицию композиции",
    "settings.restore_page":
        "Запоминать последнюю страницу",
    "settings.autoplay":
        "Воспроизводить музыку при запуске",

    "settings.check_updates":
        "Проверять обновления при запуске",
    "settings.stable_only":
        "Только стабильные релизы",
    "settings.recap_auto":
        "Автоперелистывание итогов года",
    "settings.shortcuts":
        "Горячие клавиши",

    "common.enabled": "Включено",
    "common.disabled": "Выключено",
    "common.cancel": "Отмена",
    "common.close": "Закрыть",
    "common.back": "Назад",
    "common.next": "Дальше",
    "common.save": "Сохранить",
    "common.reset": "Сбросить",
    "common.loading": "Загрузка…",
    "common.retry": "Повторить",
    "common.error": "Ошибка: {message}",
    "common.version": "Версия {version}",

    "updates.check": "Проверить обновления",
    "updates.checking": "Проверяем обновления…",
    "updates.current": "Установлена актуальная версия",
    "updates.available": "Доступна версия {version}",
    "updates.download": "Скачать обновление",

    "recap.title": "Твой музыкальный год",
    "recap.replay": "Повторить",
    "recap.play": "Подборка года",
    "recap.save": "Сохранить PNG",
    "recap.auto_on": "Авто: вкл.",
    "recap.auto_off": "Авто: выкл.",

    "cat.search_welcome":
        "Интересно, что мы сегодня послушаем?",
    "cat.search_empty":
        "Я обыскал всю Луну. Ничего не нашёл!",
    "cat.genres_empty":
        "Пока что мой любимый жанр — мурчание.",
    "cat.history_empty":
        "Здесь пока тихо. Давай оставим музыкальные следы!"
}


EN = {
    "nav.home": "Home",
    "nav.tracks": "Tracks",
    "nav.albums": "Albums",
    "nav.artists": "Artists",
    "nav.genres": "Genres",
    "nav.favorites": "Favorites",
    "nav.playlists": "Playlists",
    "nav.history": "History",
    "nav.search": "Search",
    "nav.recap": "Year in Review",
    "nav.settings": "Settings",

    "settings.title": "Settings",
    "settings.subtitle":
        "Your music. Your space.",

    "settings.general": "General",
    "settings.appearance": "Appearance",
    "settings.playback": "Playback",
    "settings.library": "Library",
    "settings.updates": "Updates",
    "settings.controls": "Controls",
    "settings.about": "About",

    "settings.language": "App language",
    "settings.language_hint": "Applies immediately",

    "settings.motion": "Animation intensity",
    "settings.motion.full": "Full",
    "settings.motion.reduced": "Reduced",
    "settings.motion.off": "Off",

    "settings.waves": "Background waves",
    "settings.stardust": "Falling stars",
    "settings.touch": "Click effects",
    "settings.cat_animation": "Lunar Cat animation",
    "settings.cat_interaction":
        "Lunar Cat click reactions",

    "settings.restore_queue":
        "Restore the last queue",
    "settings.restore_position":
        "Remember playback position",
    "settings.restore_page":
        "Remember the last page",
    "settings.autoplay":
        "Play music on startup",

    "settings.check_updates":
        "Check for updates on startup",
    "settings.stable_only":
        "Stable releases only",
    "settings.recap_auto":
        "Automatically advance recap slides",
    "settings.shortcuts":
        "Keyboard shortcuts",

    "common.enabled": "Enabled",
    "common.disabled": "Disabled",
    "common.cancel": "Cancel",
    "common.close": "Close",
    "common.back": "Back",
    "common.next": "Next",
    "common.save": "Save",
    "common.reset": "Reset",
    "common.loading": "Loading…",
    "common.retry": "Retry",
    "common.error": "Error: {message}",
    "common.version": "Version {version}",

    "updates.check": "Check for updates",
    "updates.checking": "Checking for updates…",
    "updates.current": "You are up to date",
    "updates.available": "Version {version} is available",
    "updates.download": "Download update",

    "recap.title": "Your year in music",
    "recap.replay": "Replay",
    "recap.play": "Yearly mix",
    "recap.save": "Save PNG",
    "recap.auto_on": "Auto: on",
    "recap.auto_off": "Auto: off",

    "cat.search_welcome":
        "I wonder what we'll listen to today?",
    "cat.search_empty":
        "I searched the whole Moon. Nothing!",
    "cat.genres_empty":
        "My favorite genre is still purring.",
    "cat.history_empty":
        "It's quiet here. Let's leave some musical pawprints!"
}


CATALOGS = {"ru":RU,"en":EN}


class Localization:
    def __init__(self,preferences):
        if not isinstance(preferences,Preferences):
            raise TypeError("Expected Preferences")

        self.preferences = preferences

    @property
    def language(self):
        return self.preferences.get("language")

    def set_language(self,language):
        return self.preferences.set(
            "language",language
        )

    def tr(self,key,**values):
        catalog = CATALOGS[self.language]

        template = catalog.get(
            key,RU.get(key,key)
        )

        if not values:
            return template

        return template.format_map(values)

    def subscribe(self,callback):
        def changed(key,value):
            if key == "language":
                callback(value)

        return self.preferences.subscribe(changed)
