# Locate-software

REST API бюро находок: сотрудник регистрирует вещь, пользователь подаёт заявку,
ответственный сотрудник принимает решение и оформляет выдачу.

Работают `GET /health` для проверки сервиса и `POST /auth/register` для
регистрации заявителя. Учётные записи хранятся в PostgreSQL.

Документы: [паспорт проекта](PROJECT.md),
[требования безопасности](SECURITY_REQUIREMENTS.md),
[модель угроз](THREAT_MODEL.md),
[решения безопасности и будущие проверки](SECURITY_DECISIONS.md),
[использование ИИ](AI_USAGE.md).

## Локальный запуск

Нужны Python 3.12 или новее, pip и curl. Команды выполняются из корня
репозитория. Установка, запуск и проверки выполнены на macOS с Python 3.14.6.
Для установки зависимостей нужен доступ к PyPI;
для `GET /health` база не нужна.

Команды для macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e ".[dev]"
python -m uvicorn locate.bootstrap:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

В другом терминале:

```bash
curl -i http://127.0.0.1:8000/health
```

Ожидаемый ответ (заголовки даты и сервера могут отличаться):

```http
HTTP/1.1 200 OK
content-type: application/json

{"status":"ok"}
```

Остановить сервер: `Ctrl+C` в терминале с Uvicorn.
Сервис слушает только локальный интерфейс `127.0.0.1`.
Swagger UI доступен по адресу <http://127.0.0.1:8000/docs>.

## PostgreSQL

Для [первой миграции](migrations/versions/0001_initial_schema.py) нужен запущенный
PostgreSQL с кодировкой UTF-8. Из корня репозитория в активном окружении создай
локальную базу под своей ролью PostgreSQL и примени миграции:

```bash
createdb --encoding=UTF8 locate
export LOCATE_DATABASE_URL='postgresql+psycopg:///locate'
python -m alembic upgrade head
python -m alembic current
```

`createdb` выполняется один раз. Для существующей базы начни с `export` и укажи
её адрес. После первой миграции `current` показывает `0001 (head)`. Повторный
`upgrade head` сохраняет данные. На пустой базе миграция создаёт пять предметных
таблиц и таблицу Alembic с номером версии.

Чтобы проверить миграцию и регистрацию на PostgreSQL, укажи тестовую базу:

```bash
LOCATE_TEST_DATABASE_URL="$LOCATE_DATABASE_URL" python -m pytest -q tests/postgresql
```

Для тестов нужна роль с правом создавать схемы. Каждый тест работает в своей
временной схеме. Без `LOCATE_TEST_DATABASE_URL` pytest пропускает проверки PostgreSQL.

## Регистрация

После миграции запусти Uvicorn из терминала с заданным `LOCATE_DATABASE_URL`.
В Swagger UI открой `POST /auth/register` и передай в JSON поля `login` и `password`.
Сервер создаёт заявителя и возвращает `201` с его ID, например `{"id":1}`.
Повтор с тем же логином возвращает `409`, ошибка в полях - `422`.
Формат логина и пароля описан в [D-01](SECURITY_DECISIONS.md#регистрация-и-вход).

## Проверки

[GitHub Actions](.github/workflows/ci.yml) запускает проверки для PR в `main`,
при отправке коммитов в `main` и тега `ek3`. На Python 3.14.6 CI собирает пакет,
применяет миграции к пустой базе PostgreSQL 18.6 и запускает все тесты и Ruff.

Из корня репозитория с активированным `.venv`:

```bash
python -m pip check
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

Все тесты должны пройти, `pip check` и Ruff - завершиться без ошибок.
[HTTP-тест](tests/api/test_health.py) проверяет статус, Content-Type и точный JSON
через собранное приложение. Реальный запуск Uvicorn проверяется запросом выше.
Эти проверки не подтверждают выполнение требований безопасности.

[Ruff](https://docs.astral.sh/ruff/) проверяет Python-код: например, находит
неиспользуемые импорты и проверяет форматирование. Он входит только в зависимости
для разработки (`dev`); для работы API не нужен.

[Starlette](https://fastapi.tiangolo.com/features/#starlette-features) - библиотека,
на которой построен FastAPI: маршрутизация, запросы, ответы и тестовый клиент.
Она устанавливается вместе с FastAPI, отдельно запускать или настраивать её не нужно.
Для TestClient установлен `httpx2`, рекомендованный в [документации Starlette](https://starlette.dev/testclient/).

Для фиксации демонстрируемой версии используйте `git rev-parse HEAD`;
`git status --short` должен быть пустым. Прямые зависимости заданы в
`pyproject.toml`; полный набор, включая транзитивные, зафиксирован в `requirements.lock`.
При обновлении зависимостей нужно согласованно обновить оба файла и повторить проверки.

## Архитектура

Один сервис с разделением по Clean Architecture.

```text
src/locate/
  bootstrap.py                 # create_app: сборка приложения
  domain/                      # роли, учётные записи, токены, вещи, заявки и выдачи
  infrastructure/database.py   # подключение SQLAlchemy к PostgreSQL
  presentation/api/
    routes.py                  # HTTP-маршруты
    schemas.py                 # Pydantic-схемы ответов
tests/api/test_health.py        # проверка HTTP-контракта
tests/domain/                  # роли и переходы состояний заявки и вещи
```

Uvicorn вызывает `create_app`, фабрика подключает маршруты, обработчик `/health`
возвращает ответ по схеме `HealthResponse`. Этот маршрут не читает данные и
не требует предметного сценария или репозитория.

HTTP-обработчик регистрации вызывает `RegisterUserUseCase` из `application/use_cases`.
Его реализует `RegisterUserInteractor` из `application/interactors`. Интерактор сохраняет
пользователя через `UserRepository` из `application/outbound_ports`. Фабрика `create_app`
передаёт ему реализацию `PostgresUserRepository` из слоя `infrastructure`.

| Слой | Содержание | Разрешённые зависимости внутри проекта |
| --- | --- | --- |
| `domain` | Вещи, заявки, выдачи и предметные правила | Нет |
| `application` | Сценарии, политика доступа, DTO и порты хранилища | `domain` |
| `infrastructure` | PostgreSQL, SQLAlchemy, реализация портов и транзакций | `application`, `domain` |
| `presentation` | HTTP-маршруты и Pydantic-схемы | `application` |
| `bootstrap` | Создание конкретных зависимостей и передача их сценариям | Внешние и внутренние слои |

Для предметных объектов и DTO используем обычные Python-типы. Внутренние слои не
импортируют FastAPI, Pydantic или SQLAlchemy; ORM-модели не попадают прямо в ответ.
Права проверяет сценарий по установленной сервером личности, роли и владельцу
записи. HTTP-слой отвечает за формат запроса и преобразование результата.

Следующий шаг - чтение открытого каталога из локального PostgreSQL через сценарий
и порт репозитория. Защищённые операции добавляются после аутентификации.
Для синхронной работы с БД планируются обработчики `def` и отдельная Session
на операцию; выдача потребует транзакции и защиты от конкурирующих изменений в БД.
CLI и размещение в Yandex Cloud не нужны для запуска этой версии.

### Общий контракт для ЕК3

#### Роли и модели

| Кто обращается | Доступ |
| --- | --- |
| Гость, без токена | Читает открытый каталог и карточки вещей. |
| Заявитель (`applicant`) | Подаёт заявку, читает свои заявки, меняет свои сведения и подтверждение владения до решения. |
| Сотрудник регистрации (`registration_staff`) | Добавляет и редактирует вещи, в том числе вводит скрытые признаки. |
| Ответственный сотрудник (`responsible_staff`) | Читает заявки и скрытые признаки при рассмотрении, принимает решение и оформляет выдачу. |

| Модель | Поля и связи |
| --- | --- |
| `User` | `id`, уникальный `login`, `password_hash` (Argon2id), `role`. При регистрации сервер назначает роль `applicant`. |
| `AccessToken` | `token_hash` (уникальный SHA-256), `user_id` → `User`, `issued_at`, `expires_at`. Срок действия - 48 часов, время в UTC. |
| `Item` | `id`, `public_description`, `hidden_features`, `found_place`, `found_at`, `status` (`on_hold` или `issued`). |
| `Claim` | `id`, `item_id` → `Item`, `author_id` → `User`, `applicant_details`, `ownership_evidence`, `status` (`pending`, `approved`, `rejected`), `rejection_reason` (обязательна при отказе). |
| `Issuance` | `id`, обязательный уникальный `item_id` → `Item`, `claim_id` → `Claim`, `recipient_id` и `issued_by_id` → `User`, `issued_at`. |

Для миграции предлагаем `bigint` для идентификаторов и внешних ключей,
`timestamptz` для времени. Связи в таблице обязательны.

#### Маршруты и разделение работы

| Участник | Операции |
| --- | --- |
| M1 | `POST /auth/register`, `POST /auth/get_token`, `POST /auth/revoke`. Определение пользователя и роли из токена и БД для всех защищённых маршрутов. |
| M2 | `GET /items` с поиском, `GET /items/{item_id}`, `POST /items`, `PATCH /items/{item_id}`. Открытая карточка вещи для каталога и для вложения в заявку. |
| M1 | `POST /claims`, `GET /claims` с поиском, `GET /claims/{claim_id}`, `PATCH /claims/{claim_id}`. В списке и поиске действуют те же права, что и при чтении по ID. |
| M3 | `GET /claims/{claim_id}/review` для просмотра скрытых признаков, `POST /claims/{claim_id}/decision` для решения, `POST /items/{item_id}/issuances` для выдачи по `claim_id`. |

В открытой карточке возвращаем `id`, `public_description`, `found_place`,
`found_at` и `status`. Эту же карточку получает заявитель внутри своей заявки.
Скрытые признаки для рассмотрения загружаются отдельно после проверки роли.

#### Запись в PostgreSQL

- При подаче заявки клиент передаёт `item_id`, `applicant_details` и `ownership_evidence`.
  Сервер связывает заявку с вошедшим пользователем и вещью на хранении,
  выставляет `pending`. На одну вещь может быть несколько заявок.
- При правке автор меняет только `applicant_details` и `ownership_evidence`.
  Запрос со служебным полем отклоняется целиком. Сценарий проверяет автора
  и статус при записи, чтобы правка и решение сотрудника не затёрли друг друга.
- Решение переводит `pending` в `approved` или `rejected`. Состояние вещи
  остаётся `on_hold`. Несколько одобренных заявок на одну вещь допустимы.
- При выдаче одна транзакция блокирует сначала вещь, затем заявку. Под блокировками
  сценарий проверяет, что вещь на хранении, выдачи ещё нет и заявка на эту вещь
  одобрена. Получателя берёт из заявки, сотрудника - из учётной записи,
  найденной сервером по токену. Запись выдачи и переход вещи в `issued` фиксируются вместе.
  Этот порядок блокировок общий для операций, которым нужны обе строки.
