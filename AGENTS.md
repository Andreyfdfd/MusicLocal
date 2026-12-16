# Music Local

- Рабочая точка входа Windows находится в `main.py`. Файлы `interface*.py` и `final_interface.py` относятся к предыдущим реализациям.
- Хранилище и миграции находятся в `musiclocal/database.py`, библиотека и сканирование в `library.py` и `scanning.py`, адаптер VLC в `audio.py`. История, очередь и перенос профиля реализованы отдельно.
- Сохраняй исходные музыкальные файлы. Миграции и сканирование при разработке проверяй на отдельном профиле или копии базы. Используй `LOCALMUSIC_PROFILE_DIR`, чтобы задать каталог проверки.
- Для визуальных пакетов создавай рабочую ветку от согласованной базы. Ветка `main` остаётся стабильной.
- Используй оригинальный ресурс `assets/local_music_moon.png`. Общая палитра и контракт размеров находятся в `musiclocal/design_tokens.json`. Правила Lunar Flow и статус их приёмки описаны в [дизайн-системе](docs/lunar-flow/design-system.md).
- Lunar Flow является штатным интерфейсом версии 2.0. Для проверки используй отдельный профиль или демо-скрипт. Сохраняй утверждённые композицию, палитру и взаимодействия.
- Windows 2.0.0 принята владельцем. Утверждённая Windows-версия объединяется с `main`. MIT собственного кода утверждена; публикация установщика ждёт выполнения лицензионных обязанностей по зависимостям и исходникам.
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

## Lunar Open Source — обязательный стандарт (решение владельца 2026-12-16)

- MIT утверждена для собственного кода и документации Lunar, на которые владелец вправе выдавать лицензию. Сохраняй корневой LICENSE и существующие авторские уведомления. Не перелицензируй сторонний код, ресурсы или чужие вклады без разрешения.
- При начале следующей задачи проверь LICENSE, README (RU/EN), метаданные пакетов и раздел «О приложении»: укажи MIT для собственного кода, ссылку на LICENSE и отдельные условия сторонних компонентов. Удали устаревшие сообщения об ожидании выбора лицензии.
- Перед публикацией сборок проведи аудит зависимостей, ресурсов и транзитивных лицензий. Соблюдай GPL/LGPL и иные применимые условия, предоставляй соответствующие исходники и уведомления, когда это требуется. MIT собственного кода не означает MIT всей сборки. Не объявляй релиз готовым до выполнения этих обязанностей.
- Lunar Live Validation: резервирование, изолированные тесты, прогресс PowerShell, откат при провале и автоматический запуск приложения после успешных проверок для визуальной приёмки (где применимо).
- Стандарт действует только для MusicLocal, LunarDownloader, LunarConverter, LunarShell, Lunar-Web, LunarBooks и будущих явно утверждённых продуктов Lunar; не распространяй его на независимые проекты.

## Local development reference

See docs/LUNAR_LOCAL_DEVELOPMENT.md for the previous
Windows development instructions. This AGENTS.md
takes precedence if instructions conflict.
