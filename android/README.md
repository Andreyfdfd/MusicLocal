# Music Local Android · Foundation 1.0

Один модуль `app`. Экран на Kotlin и Compose наблюдает за состоянием медиатеки и плеера через StateFlow. MediaStore даёт локальные URI, Room хранит индекс названий и исполнителей, а Media3 управляет очередью и системным уведомлением. Аудиофайлы открываются только на чтение.

## Сборка и запуск

Установите JDK 21, Android SDK Platform 37.1, SDK Build-Tools 36.0.0 и Platform-Tools. Для проверки запустите эмулятор Android 17 (API 37.0). Минимальная версия приложения — Android 8 (API 26). Укажите путь к SDK через `ANDROID_HOME` или откройте каталог `android/` как проект в Android Studio.

Выполните из корня репозитория в PowerShell.

```powershell
Set-Location android
.\gradlew.bat :app:assembleDebug :app:testDebugUnitTest :app:lintDebug
adb -e install -r app/build/outputs/apk/debug/app-debug.apk
adb -e shell am start -n io.github.andreyfdfd.musiclocal/.MainActivity
```

Для нескольких подключённых эмуляторов замените `-e` на `-s <serial>` из `adb devices`. На Linux и macOS используйте `./gradlew`. Debug APK находится в [app/build/outputs/apk/debug/app-debug.apk](app/build/outputs/apk/debug/app-debug.apk).

Версии закреплены в [конфигурации Gradle](build.gradle.kts) и [конфигурации приложения](app/build.gradle.kts). Gradle Wrapper проверяет SHA-256 дистрибутива. [Матрица AGP и Gradle](https://developer.android.com/build/releases/agp-9-4-0-release-notes) · [Kotlin и AGP](https://kotlinlang.org/docs/gradle-configure-project.html) · [KSP](https://github.com/google/ksp/releases/tag/2.3.15) · [Compose BOM](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler) · [AndroidX stable](https://developer.android.com/jetpack/androidx/versions/stable-channel) · [Coroutines](https://github.com/Kotlin/kotlinx.coroutines/releases/tag/1.11.0) · [JSON](https://github.com/Kotlin/kotlinx.serialization/blob/master/CHANGELOG.md)

## Проверка на чистом эмуляторе

1. Нажмите **Разрешить доступ** и отклоните системный запрос. Главная остаётся доступной и предлагает снова запросить доступ или открыть настройки.
2. Разрешите чтение аудио. На эмуляторе без треков появится сообщение **Треков пока нет**. На Android 13 и новее запрашивается `READ_MEDIA_AUDIO`, на Android 8–12 используется `READ_EXTERNAL_STORAGE`. [Правила MediaStore](https://developer.android.com/training/data-storage/shared/media)
3. Поместите два тестовых WAV в общую папку **Music** эмулятора через Android Studio или `adb push`. Убедитесь, что Android проиндексировал файлы, затем нажмите **Обновить**. Нажмите первую строку и проверьте паузу, возобновление и переход между треками.
4. Сверните приложение, раскройте системную шторку и проверьте паузу и возобновление на карточке Music Local. [Фоновое воспроизведение Media3](https://developer.android.com/media/media3/session/background-playback)

## Переносимый профиль

[ProfileReader](app/src/main/java/io/github/andreyfdfd/musiclocal/profile/ProfileReader.kt) проверяет профиль `music-local-profile` версии 1 и возвращает упорядоченные записи в памяти. Тест использует [синтетический экспорт](app/src/test/resources/windows-profile-v1.json), полученный вызовом действующего `export_profile` на временной SQLite. Экспорт содержит два идентификатора, плейлист с двумя треками в заданном порядке и две сессии, одна из которых ещё открыта. Исходная реализация находится в [transfer.py](../musiclocal/transfer.py) и [identity.py](../musiclocal/identity.py).

При привязке профиля к устройству применяется следующий порядок.

1. Перечислить доступные аудио через MediaStore. Идентификатор записи MediaStore и её том дают локальный `content://` URI. Его доступность проверяется заново после повторной индексации или изменения прав.
2. По разрешённому URI открыть исходные байты. Добавить в SHA-256 размер файла как 8 байт big-endian. Для размера до 98 304 байт включительно добавить всё содержимое. Для больших файлов добавить три блока по 32 768 байт со смещений `0`, `(size - 32768) / 2` с округлением вниз и `size - 32768`. Результат — `sha256-sample-v1:` и 64 строчных шестнадцатеричных символа. При неизвестном размере, неполном чтении или отзыве доступа оставить привязку нерешённой.
3. Сопоставлять по полному `media_id`. При нескольких совпадениях предпочитать уже выбранный доступный URI. Если выбора нет, показать кандидатов для подтверждения. Записи без совпадений и `legacy-path-v1:` сохранить для последующего ручного сопоставления. Название и исполнитель помогают пользователю выбрать файл.

Пакет 1 проверяет только чтение формата. Вычисление идентификатора по URI, запись импортированных данных, разрешение конфликтов и тестирование синхронизации входят в последующие пакеты.

## Границы проверки

На эмуляторе Android 17 (API 37.0, x86_64) проверены первый запуск, отказ и выдача доступа, пустая медиатека, индексация и воспроизведение двух синтетических WAV, переключение треков, пауза и возобновление из приложения и системной карточки. Проверка системной карточки выполнена после сворачивания приложения. В файле Room подтверждены две записи с `content://media/` URI и результат `integrity_check = ok`.

Debug-сборка и четыре JVM-теста прошли. Lint завершился без ошибок с предупреждениями о более новом Gradle, форме значка и дополнительной декларации резервного копирования для Android 8–11. Для компиляции Compose потребовалась платформа 37.1. В песочнице Gradle не смог получить блокировку debug-ключа, сборка прошла в отдельном процессе вне песочницы.

Индекс обновляется при возврате на главный экран и по кнопке **Обновить**. Очередь строится из текущего снимка списка и живёт в медиасессии до остановки сервиса. Восстановление позиции после завершения процесса, большие медиатеки и редкие кодеки требуют отдельных проверок. В проект включены только исходники Android, оригинальная луна и синтетическая JSON-фикстура.
