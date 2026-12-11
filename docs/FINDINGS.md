# Реестр находок по кандидату 7707ae1

## Образ

В [отчёте Trivy 0.77.0](https://github.com/Ksiren/Locate-software/actions/runs/48772204812/artifacts/16516103052) по образу из [решения о выпуске](RELEASE_DECISION.md) 0 CRITICAL, 48 HIGH, 56 MEDIUM, 69 LOW и 18 UNKNOWN. Это записи по пакетам. Ниже разобраны все 12 уникальных HIGH; UNKNOWN означает, что для записи оценка не задана. Уровни ниже HIGH и UNKNOWN не проходили индивидуальный разбор.

| HIGH (число записей) | Применимость и решение для стенда |
| --- | --- |
| `util-linux` (36), CVE-2026-76642, -78408, -78409, -78410 | Trivy сопоставил четыре CVE с каждым из девяти бинарных пакетов одного исходного пакета. В образе есть `mount` и `nsenter`; в проверенных маршрутах вызовов нет. Принимаем остаточный риск при ограничениях стенда. [Debian](https://security-tracker.debian.org/tracker/source-package/util-linux) |
| `ncurses` (4), CVE-2025-69720 | Затронута `infocmp`; утилита есть в образе. API не принимает описания терминалов для её обработки. Риск принят. [Debian](https://security-tracker.debian.org/tracker/CVE-2025-69720) |
| `libsqlite3-0` (3), CVE-2026-119373, -119374, -119379 | Библиотека установлена. Сервис подключается к PostgreSQL и не принимает базы SQLite от клиента. Риск пересматривается при добавлении такого импорта или SQLite. [Адаптер БД](../src/locate/infrastructure/postgresql/connection.py) · [SQLite в Debian](https://security-tracker.debian.org/tracker/source-package/sqlite3) |
| `libacl1` (1), CVE-2026-54369 | Библиотека есть; Locate не меняет файловые ACL по переданному пользователем пути. Исправленная версия в отчёте отсутствует. Риск принят для стенда. [Debian](https://security-tracker.debian.org/tracker/CVE-2026-54369) |
| `libsystemd0`, `libudev1` (2), CVE-2026-16742 | CVE касается службы `systemd-homed`. Её исполняемого файла в проверенном образе нет. [Debian](https://security-tracker.debian.org/tracker/CVE-2026-16742) |
| `perl-base` (1), CVE-2026-9538 | В поставке отсутствует файл уязвимого модуля `Archive/Tar.pm`. API не распаковывает загружаемые архивы. [Debian](https://security-tracker.debian.org/tracker/CVE-2026-9538) |
| `setuptools` (1), CVE-2025-47273 | В pip есть `_vendor/pkg_resources` с метаданными 70.3.0. В образе и вложенном wheel pip нет `setuptools/package_index.py` с уязвимым методом. Отдельная версия для сборки в lock-файле - 84.2.1. [Описание PyPA](https://github.com/pypa/setuptools/security/advisories/GHSA-5rjg-fvgr-3xxf) |

При повторной проверке состава используйте сохранённый `locate-image.tar.gz`: проверьте его по приложенной SHA-256, загрузите через `docker load` и сравните ID с решением. Состав файлов следует проверять в итоговой файловой системе образа после применения всех слоёв.

## Закрытые находки и проверки приложения

| Результат | Решение и повторная проверка |
| --- | --- |
| CRITICAL прежнего образа: `perl-base`, SQLite и MiniZip | После обновления пакетов и перехода на Debian 13 число CRITICAL снизилось с 5 до 0. [История изменения](https://github.com/Ksiren/Locate-software/pull/23) · [Отчёт кандидата](https://github.com/Ksiren/Locate-software/actions/runs/48772204812/artifacts/16516103052) |
| SCA: две CVE в `opentelemetry-api` и одна в сборочном `setuptools` | Обновления и первый повторный аудит описаны в [индексе](EK3_EVIDENCE.md#аудит-зависимостей-m2). На кандидате pip-audit проверил 35 зависимостей, находок 0. В том же артефакте Gitleaks вернул пустой список по истории данного SHA. [JSON-отчёты](https://github.com/Ksiren/Locate-software/actions/runs/48772204761/artifacts/16517518111) |
| SAST: прежние срабатывания S105 и S608 | Уточнено имя константы и изменено построение параметризованного SQL. На кандидате в SARIF 0 результатов группы Ruff S для приложения и миграций. [Описание](../README.md#проверки) · [SARIF](https://github.com/Ksiren/Locate-software/actions/runs/48772204761/artifacts/16516692274) |
| ZAP 10021 (Low), 11 записей | Отсутствует `X-Content-Type-Options: nosniff`. Браузер может попытаться определить тип содержимого. Принимаем для локального JSON API с тестовыми данными; M1 пересматривает перед подключением публичного браузерного клиента. [Записи ZAP](evidence/zap-7707ae1.tsv) |
| ZAP 10111 и 10112 (Informational), 5 записей | Сканер распознал запросы входа и ответ с данными сессии. Для сценария с четырьмя учётными записями это ожидаемо. [Область прогона](DAST.md) |
