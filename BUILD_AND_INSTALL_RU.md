# Hear Assist 3.1 — подробная инструкция по GitHub, сборке и установке

Инструкция рассчитана на Windows-компьютер и репозиторий `PaaLadin/hear-assist`. Самый безопасный вариант — собрать 3.1 в отдельной ветке, не перезаписывая `main` и не уничтожая исходную ветку прототипа.

## 1. Что находится в архиве

Архив содержит готовое содержимое корня Gradle-проекта:

- `.github/workflows/build-apk.yml` — сборка APK в GitHub Actions;
- `app/` — Android-приложение, Kotlin, JNI, C++, CMake и манифест;
- `gradle/libs.versions.toml` — версии Android Gradle Plugin и Oboe;
- `gradle.properties` — единый список версий Gradle, SDK, NDK, CMake и приложения;
- `settings.gradle.kts`, `build.gradle.kts` — настройки проекта;
- `.java-version` — JDK 17;
- инструкции и лицензия.

В архиве **нет** папки с названием проекта поверх файлов. После распаковки внутри каталога `hear-assist-3.1-low-latency` сразу должны находиться `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `app/`, `gradle/` и `.github/`.

Также намеренно нет `gradlew`, `gradlew.bat` и `gradle-wrapper.jar`. В присланном архиве v3-native-prototype был только `gradle/wrapper/gradle-wrapper.properties`, то есть неполный Wrapper. Чтобы избежать ситуации, когда Actions берёт произвольный Gradle с runner, новый workflow сам устанавливает строго указанную версию Gradle 9.6.0 из `gradle.properties` и вызывает её напрямую. Подробности — в [BUILD_VERSIONS.md](BUILD_VERSIONS.md).

## 2. Подготовить отдельную ветку (Windows PowerShell)

### Шаг 1. Скачать и распаковать ZIP

Скачайте архив `HearAssist_3_1_Low_Latency_GitHub.zip` и распакуйте его, например, в:

`C:\Users\ВАШ_ПОЛЬЗОВАТЕЛЬ\Downloads\hear-assist-3.1-low-latency`

Не переименовывайте и не перемещайте отдельные файлы внутри распакованного каталога. Обратите внимание: `.github` — скрытый каталог; его нельзя потерять при копировании.

### Шаг 2. Клонировать текущую ветку прототипа

Убедитесь, что установлен Git for Windows. Откройте PowerShell и выполните:

```powershell
git clone --branch v3-native-prototype --single-branch https://github.com/PaaLadin/hear-assist.git
cd hear-assist
git switch -c v3.1-low-latency
```

Это создаст новую ветку `v3.1-low-latency` на основе присланной ветки `v3-native-prototype`. Ветка `main` останется нетронутой.

### Шаг 3. Скопировать файлы проекта в корень репозитория

Подставьте фактический путь к распакованному архиву:

```powershell
$source = "C:\Users\ВАШ_ПОЛЬЗОВАТЕЛЬ\Downloads\hear-assist-3.1-low-latency"
robocopy $source . /E /R:2 /W:1
if ($LASTEXITCODE -ge 8) { throw "Копирование robocopy завершилось с ошибкой: $LASTEXITCODE" }
```

`robocopy` копирует в том числе скрытый каталог `.github`. Копировать нужно **содержимое** каталога архива в корень репозитория, а не сам каталог как вложенную папку.

### Шаг 4. Удалить старый неполный Gradle Wrapper

В исходной ветке лежит устаревший `gradle/wrapper/gradle-wrapper.properties`, но отсутствуют необходимые wrapper-скрипты и JAR. Удалите только старую папку `gradle/wrapper`:

```powershell
if (Test-Path .\gradle\wrapper) {
    Remove-Item .\gradle\wrapper -Recurse -Force
}
```

Не удаляйте `gradle/libs.versions.toml` — это новый каталог версий, он нужен для сборки.

### Шаг 5. Проверить изменения и отправить ветку

```powershell
git status --short
git add -A
git commit -m "Hear Assist 3.1: low-latency native audio"
git push -u origin v3.1-low-latency
```

После push GitHub Actions запустит сборку автоматически.

## 3. Где забрать APK

1. Откройте репозиторий: https://github.com/PaaLadin/hear-assist
2. Перейдите во вкладку **Actions**.
3. Откройте запуск workflow **Hear Assist 3.1 — Android APK** для ветки `v3.1-low-latency`.
4. Дождитесь зелёного статуса **Success**.
5. Внизу страницы запуска найдите **Artifacts** и скачайте `hear-assist-3.1.0-debug`.
6. Распакуйте скачанный artifact ZIP — внутри будет APK.

В workflow также есть ручной запуск: **Actions → Hear Assist 3.1 — Android APK → Run workflow**, выберите ветку `v3.1-low-latency`.

Если сборка завершилась ошибкой, откройте красный job **Build Android APK** и смотрите первый шаг, завершившийся ошибкой. Типовые причины и точки проверки:

- Gradle: значение `hearAssist.gradleVersion` в `gradle.properties`; workflow читает его оттуда.
- Android SDK, NDK и CMake: значения `hearAssist.compileSdk`, `hearAssist.buildToolsVersion`, `hearAssist.ndkVersion` и `hearAssist.cmakeVersion` в том же файле.
- Oboe: версия `oboe` в `gradle/libs.versions.toml`; репозиторий Google Maven уже настроен в `settings.gradle.kts`.
- Kotlin: не добавляйте `org.jetbrains.kotlin.android`; используется встроенная поддержка Kotlin в AGP 9.5.3.
- Gradle Wrapper: сообщение об отсутствии `gradlew` ожидаемо и не является ошибкой; GitHub Actions вызывает установленный точный Gradle напрямую.

## 4. Установить на Pixel 7 или другой Android-смартфон

1. Перенесите APK на телефон.
2. Откройте APK через Files/Файлы.
3. При запросе Android разрешите установку приложений из этого источника.
4. Запустите Hear Assist и разрешите доступ к микрофону.
5. Подключите наушники до нажатия START.
6. Установите небольшую системную громкость наушников, затем нажмите START.
7. Начальное усиление — 1,0×. Поднимайте его постепенно, пока звук не станет достаточно отчётливым.
8. Для остановки нажмите STOP в приложении либо Stop в постоянном уведомлении Android.

Не начинайте с максимальной громкости или усиления. Цифровой ограничитель защищает от переполнения сигнала в приложении, но не измеряет и не ограничивает фактическое звуковое давление на наушниках.

Приложение использует маршрут микрофона, выбранный Android. Оно не принуждает систему выбирать встроенный микрофон телефона и не включает телефонный Bluetooth-режим. Если смартфон переключил вход на микрофон Bluetooth-гарнитуры, доступные параметры маршрута зависят от Android и конкретных наушников.

### Если Bluetooth всё ещё заметно запаздывает

Это уже не обязательно задержка приложения. В справке Oboe отмечается, что значительная часть задержки Bluetooth может находиться в буферах самой гарнитуры. Для осторожной проверки можно по очереди попробовать два системных параметра Android (они меняют поведение Bluetooth и других приложений тоже):

1. В **Параметрах разработчика → Bluetooth Audio Codec** оставить только кодек, который реально поддерживается гарнитурой. Доступный список зависит от модели; не все кодеки, которые предлагает Android, поддерживаются конкретными наушниками. После смены кодека переподключите гарнитуру.
2. В **Параметрах разработчика** проверить переключатель **Disable Bluetooth A2DP hardware offload**. После изменения перезапустите Bluetooth или телефон и повторите проверку. На одних сочетаниях телефона и гарнитуры это может помочь, на других — увеличить задержку или вызвать пропуски. При ухудшении верните исходное состояние.

Эти настройки не являются гарантированным ускорением и не управляются Hear Assist. Они вынесены отдельно, чтобы не заставлять приложение менять системный Bluetooth-профиль или качество связи без согласия пользователя. См. [заметки Oboe о Bluetooth-аудио](https://github.com/google/oboe/wiki/TechNote_BluetoothAudio).

## 5. Важное про обновление с версии 3.0

В новой сборке сохранены:

- `applicationId = com.paaladin.hearassist`;
- `versionCode` увеличен с 30 до 31;
- `versionName` изменён с 3.0.0 на 3.1.0.

Это правильная связка для обновления приложения, но Android дополнительно проверяет подпись APK. GitHub-hosted runner создаёт debug-подпись в своей среде; при новом запуске runner может иметь другой debug keystore. Поэтому Android может отказать в установке нового debug APK поверх установленной версии 3.0.

Для первого перехода на debug APK 3.1 может потребоваться удалить старую debug-версию и установить новую. Удаление приложения стирает его локальные данные. Чтобы в дальнейшем устанавливать обновления без удаления, используйте постоянный keystore и подписанный Release APK по следующему разделу.

## 6. Настроить постоянную подпись Release APK (необязательно)

Это необязательно для обычной сборки debug APK. Настройка нужна, когда вы хотите, чтобы последующие Release APK можно было устанавливать поверх предыдущих без удаления приложения.

### Шаг 1. Один раз создать keystore

На компьютере с JDK 17 выполните:

```powershell
keytool -genkeypair -v -keystore hear-assist-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias hear-assist-release
```

Сохраните keystore и пароли в надёжном месте. Не добавляйте `.jks` в GitHub-репозиторий и не отправляйте его в обычный commit. Если потерять keystore или пароли, подписывать совместимые обновления этим ключом больше не получится.

### Шаг 2. Получить Base64

В PowerShell из каталога, где лежит keystore:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes(".\hear-assist-release.jks")) | Set-Clipboard
```

Содержимое буфера обмена — значение секрета `ANDROID_KEYSTORE_BASE64`.

### Шаг 3. Добавить четыре Repository secrets

На GitHub откройте **Settings → Secrets and variables → Actions → New repository secret** и создайте:

| Secret | Значение |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | Base64 из предыдущего шага |
| `ANDROID_KEYSTORE_PASSWORD` | пароль keystore |
| `ANDROID_KEY_ALIAS` | `hear-assist-release` |
| `ANDROID_KEY_PASSWORD` | пароль ключа |

В workflow секретный файл создаётся только на runner во временном каталоге. Он не попадает в исходники или artifact.

### Шаг 4. Запустить сборку

Повторно запустите workflow. Debug APK будет собран как обычно; при наличии всех четырёх secrets дополнительно соберётся и появится artifact `hear-assist-3.1.0-release-signed`.

Для последующих версий используйте тот же keystore и увеличивайте `hearAssist.versionCode` в `gradle.properties`. Не создавайте новый ключ для каждой версии.

## 7. Локальная сборка (если есть Android SDK)

Нужны JDK 17, Gradle 9.6.0, Android SDK Platform 37, Build Tools 36.0.0, NDK 28.2.13676358 и CMake 3.22.1. Для IDE подходит стабильная Android Studio Rabbit 3 (2026.2.3): она поддерживает API 37 и стабильную ветку AGP 9.5.x.

После установки инструментов и принятия Android SDK licenses из корневой папки проекта:

```powershell
gradle --version
gradle :app:assembleDebug
```

APK появится в:

`app\build\outputs\apk\debug\app-debug.apk`

Android Studio также может открыть проект как Gradle-проект, но поскольку Wrapper здесь намеренно не используется, укажите установленный Gradle 9.6.0 и Gradle JDK 17. Самый воспроизводимый вариант для этого архива — GitHub Actions.

## 8. Если нужно изменить версии в будущем

Меняйте версии только в их источниках:

- Gradle, SDK, NDK, CMake и версия приложения — `gradle.properties`;
- AGP и Oboe — `gradle/libs.versions.toml`;
- JDK — `.java-version`.

GitHub Actions читает значения Gradle/SDK/NDK/CMake из `gradle.properties`; отдельные install-команды в workflow вручную редактировать не нужно. При обновлении AGP сначала проверьте совместимую версию Gradle и требования к JDK/SDK. Не обновляйте AGP, Gradle и Kotlin-плагин независимо друг от друга.
