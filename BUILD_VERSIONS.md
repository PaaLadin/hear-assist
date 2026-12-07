# Hear Assist 3.1 — закреплённые версии сборки

Матрица проверена на **7 декабря 2026 года**. В проекте используется последняя стабильная версия Android Gradle Plugin 9.5.3, а не AGP 9.6.0: по официальному реестру AGP 9.6.0 пока относится к preview (alpha), тогда как стабильный AGP 9.5.3 поставляется вместе с Android Studio Rabbit 2 Patch 3. Стабильная ветка Android Studio Rabbit 3 поддерживает AGP до 9.5 и API 37. Это позволяет не смешивать preview-плагин с актуальной стабильной IDE.

| Компонент | Закреплённая версия | Где задано |
|---|---:|---|
| Android Studio (если нужна IDE) | Rabbit 3 / 2026.2.3 stable | Совместимо с AGP 9.5.x; API 37 поддерживается |
| Android Gradle Plugin | 9.5.3 | `gradle/libs.versions.toml` |
| Gradle | 9.6.0 | `gradle.properties` (`hearAssist.gradleVersion`) |
| JDK | 17 | `.java-version` |
| Compile SDK | 37 | `gradle.properties` (`hearAssist.compileSdk`) |
| Android Build Tools | 36.0.0 | `gradle.properties` (`hearAssist.buildToolsVersion`) |
| Android NDK | 28.2.13676358 | `gradle.properties` (`hearAssist.ndkVersion`) |
| CMake | 3.22.1 | `gradle.properties` (`hearAssist.cmakeVersion`) |
| Oboe Android Prefab/AAR | 1.11.0 | `gradle/libs.versions.toml` |
| Minimum Android API | 23 (Android 6.0) | `gradle.properties` (`hearAssist.minSdk`) |
| Target Android API | 35 | `gradle.properties` (`hearAssist.targetSdk`) |
| Версия приложения | 3.1.0 / versionCode 31 | `gradle.properties` |

## Почему выбраны эти версии

- **AGP 9.5.3** — последняя стабильная patch-версия ветки 9.5 на дату проверки. AGP 9.5 supports API 37, требует Gradle не ниже 9.6.0, использует JDK 17 и Build Tools 36.0.0 по умолчанию. Android Studio Rabbit 2 Patch 3 был выпущен вместе с AGP 9.5.3; более новый Rabbit 3 сохраняет поддержку ветки AGP 9.5.
- **Gradle 9.6.0** — точная минимальная/стандартная версия для AGP 9.5; она закреплена, а не берётся из случайно установленного runner.
- **JDK 17, NDK 28.2.13676358, Build Tools 36.0.0** — соответствуют официальной матрице AGP 9.5.
- **Oboe 1.11.0** — актуальный стабильный upstream-релиз на дату проверки; Android AAR доступен из Google Maven и содержит Prefab-метаданные для CMake.

AGP 9.6.0 не используется: на дату проверки он указан как preview `9.6.0-alpha08`, а стабильный Android Studio Rabbit 3 поддерживает AGP только до 9.5. Закрепление 9.5.3 уменьшает риск рассинхронизации IDE, Gradle и CI.

## Kotlin

AGP 9.x включает встроенную поддержку Kotlin. Поэтому отдельный `org.jetbrains.kotlin.android` plugin намеренно не подключается. Не добавляйте старый Kotlin Android plugin поверх встроенной поддержки AGP — это создаёт потенциальный конфликт плагинов.

## Gradle Wrapper

В этом архиве намеренно нет `gradlew`, `gradlew.bat` и `gradle-wrapper.jar`: исходная ветка v3-native-prototype содержала только `gradle/wrapper/gradle-wrapper.properties`, то есть неполный Wrapper. Вместо этого GitHub Actions устанавливает **точно Gradle 9.6.0** через `gradle/actions/setup-gradle@v6`, читая версию из `gradle.properties`, и вызывает `gradle assembleDebug`. Runner не использует произвольный заранее установленный Gradle.

Для локальной сборки из командной строки установите JDK 17, Gradle 9.6.0 и закреплённые Android SDK/NDK/CMake packages. Запускайте `gradle :app:assembleDebug` из корня проекта.

## GitHub Actions

Workflow закрепляет runner `ubuntu-24.04` и использует `actions/checkout@v7`, `actions/setup-java@v6`, `android-actions/setup-android@v4`, `gradle/actions/setup-gradle@v6`, `actions/upload-artifact@v7`. Gradle, SDK, NDK и CMake читаются из `gradle.properties`, чтобы версия не была продублирована в нескольких местах.
