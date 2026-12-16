# Music Local

- Рабочая точка входа Windows находится в `main.py`. Файлы `interface*.py` и `final_interface.py` относятся к предыдущим реализациям.
- Хранилище и миграции находятся в `musiclocal/database.py`, библиотека и сканирование в `library.py` и `scanning.py`, адаптер VLC в `audio.py`. История, очередь и перенос профиля реализованы отдельно.
- Сохраняй исходные музыкальные файлы. Миграции и сканирование при разработке проверяй на отдельном профиле или копии базы. Используй `LOCALMUSIC_PROFILE_DIR`, чтобы задать каталог проверки.
- Для визуальных пакетов создавай рабочую ветку от согласованной базы. Ветка `main` остаётся стабильной.
- Используй оригинальный ресурс `assets/local_music_moon.png`. Общая палитра и контракт размеров находятся в `musiclocal/design_tokens.json`. Правила Lunar Flow и статус их приёмки описаны в [дизайн-системе](docs/lunar-flow/design-system.md).
- Lunar Flow является штатным интерфейсом версии 2.0. Для проверки используй отдельный профиль или демо-скрипт. Сохраняй утверждённые композицию, палитру и взаимодействия.
- Windows 2.0.0 принята владельцем. Утверждённая Windows-версия объединяется с `main`. Публикация установщика ждёт решения о лицензии и выполнения обязанностей по исходникам.
- Windows-установщик собирается через `scripts/build-release.ps1`. Установщик, рабочий профиль пользователя и резервные копии хранятся вне Git.
- Следующий этап проекта — Android. Разработку приложения начинай по отдельной задаче, используя утверждённые межплатформенные контракты.
- Тексты песен и сведения об аудиопотоке читай локально из фоновой задачи при открытом экране прослушивания. Привязывай результаты к пути текущей композиции и перематывай через действующий аудиоконтракт.
- Сохраняй русские надписи интерфейса и оригинальные музыкальные метаданные. Переиспользуй фоновые сервисы, ограничивай количество живых виджетов и перерисовывай только область, где идёт анимация.
- Запускай `python -m unittest discover -s tests` с отдельным профилем. Для визуальной проверки Windows используй скриншоты реального приложения с синтетическими данными.

## Lunar Recap — Protected Easter Eggs

- Preserve all approved author Easter eggs.
- Never remove or materially change them without explicit owner approval.
- Keep Windows and Android catalogs compatible.
- Add new portraits through data-driven catalogs.
- Preserve original artist metadata.
- Never silently merge normal artist statistics.
- Do not match ambiguous aliases without evidence.
- Rank portraits using real listening time.
- Navigation must remain locked until the scene is fully prepared and revealed.
- Escape must remain available during transitions.
- Respect reduced-motion settings.
- Preserve the original Lunar Cat mascot.


## Release 2.2.0 gate

Owner approval of the tested installer and third-party license compliance are required before public release. Commit reviewed source, tests and docs to main, tag the exact release commit v2.2.0, publish installer and SHA-256 as release assets, never commit user profiles or binaries. Preserve Lunar Cat and use isolated test profiles.
