# Locate-software

REST API бюро находок: сотрудник регистрирует вещь, пользователь подаёт заявку,
ответственный сотрудник принимает решение и оформляет выдачу.

Работают `GET /health`, регистрация заявителя (`POST /auth/register`), вход
(`POST /auth/get_token`), отзыв токена (`POST /auth/revoke`), подача заявки
(`POST /claims`), чтение по ID (`GET /claims/{claim_id}`) и список с поиском (`GET /claims`).
Данные хранятся в PostgreSQL.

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

Чтобы проверить миграцию и сценарии API на PostgreSQL, укажи тестовую базу:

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

## Вход и текущий пользователь

`POST /auth/get_token` принимает `login` и `password` в JSON. При успехе ответ
`200` содержит `access_token` и `expires_at` в UTC. Токен действует 48 часов.
Неверный логин или пароль возвращает `401`.

Для маршрутов M3 импортируй `CurrentUser` из `locate.presentation.api.current_user`
и добавь параметр `current_user: CurrentUser` в обработчик. Зависимость читает
`Authorization: Bearer <access_token>` и получает из БД `current_user.id` и
`current_user.role`. При отсутствующем или недействительном токене маршрут вернёт
`401`. Сценарий M3 проверяет роль `UserRole.RESPONSIBLE_STAFF`.

Для выхода отправь `POST /auth/revoke` с заголовком `Authorization: Bearer <access_token>`,
пустым телом и без query-параметров. После `204 No Content` следующий защищённый запрос
с этим токеном получит `401`. Другие токены пользователя продолжают работать.
Повторный отзыв, отзыв неизвестного токена корректного формата и отзыв просроченного
токена также возвращают `204`. При отсутствующем или неверном заголовке ответ - `401`.

## Подача заявки

Отправь `POST /claims` с токеном заявителя в `Authorization: Bearer <access_token>`
и тремя полями в JSON.

```json
{"item_id": 12, "applicant_details": "Анна, группа 247", "ownership_evidence": "На ремешке мои инициалы"}
```

Сервер берёт автора из `CurrentUser` и возвращает `201`, например `{"id": 7, "status": "pending"}`.
Вещь остаётся на хранении и может получить другие заявки. Для такого запроса без действующего
токена ответ - `401`, для сотрудника - `403`, для отсутствующей вещи - `404`, для уже выданной - `409`.
При лишних полях, в том числе `author_id` или `status`, запрос отклоняется с `422`.

## Чтение заявки

`GET /claims/{claim_id}` с Bearer-токеном возвращает автору или ответственному сотруднику
сведения заявителя, подтверждение владения, статус и причину отказа. Вложенная карточка
`item` содержит только `id`, `public_description`, `found_place`, `found_at` и `status`.
Для заявителя чужая и отсутствующая заявка дают одинаковый `404`. Сотрудник регистрации
получает `403`. Без действующего токена сервер возвращает `401`.

`GET /claims` возвращает массив заявок в порядке возрастания ID. У каждого элемента
те же поля, что и при чтении по ID. Заявитель видит свои заявки, ответственный
сотрудник - заявки всех авторов. Если совпадений нет, ответ - `200` и `[]`.

Например, `GET /claims?q=часы` ищет подстроку в открытом описании вещи, месте находки,
сведениях заявителя и его подтверждении владения. Поиск игнорирует регистр и пробелы
по краям запроса, воспринимает `%` и `_` буквально. Пустой `q` возвращает весь доступный
список. Для поиска по кириллице используется встроенная сортировка PostgreSQL 18
`pg_unicode_fast`.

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

Locate - один сервис на FastAPI с общей предметной моделью и PostgreSQL.
Код разделён по Clean Architecture. Слой `application` определяет, как
HTTP-обработчик вызывает сценарий и какие операции сценарий может выполнить с данными.

| Где в `src/locate` | За что отвечает |
| --- | --- |
| [domain](src/locate/domain) | Модели и предметные правила. Например, новая заявка `ClaimSubmission` получает статус `pending`, а `Claim.approve()` проверяет, что заявка ожидает решения. |
| [application/use_cases](src/locate/application/use_cases) | Входной контракт сценария. Определяет аргументы и результат `execute`, а также ошибки, которые обрабатывает вызывающая сторона. |
| [application/interactors](src/locate/application/interactors) | Реализации UseCase. Интерактор выполняет один сценарий, применяет предметные правила и вызывает нужные ему порты. |
| [application/outbound_ports](src/locate/application/outbound_ports) | Интерфейсы репозиториев. Описывают, какие операции с данными нужны интерактору. |
| [infrastructure/postgresql/connection.py](src/locate/infrastructure/postgresql/connection.py) | Подключение SQLAlchemy к PostgreSQL. |
| [infrastructure/postgresql/repositories](src/locate/infrastructure/postgresql/repositories) | Реализации портов для пользователей, токенов и заявок. Здесь выполняются SQL-запросы и транзакции. |
| [infrastructure/security](src/locate/infrastructure/security) | Проверка пароля по хешу Argon2id. |
| [presentation/api](src/locate/presentation/api) | Маршруты FastAPI и схемы Pydantic. Обработчик проверяет формат запроса, вызывает UseCase и переводит результат или ошибку в HTTP-ответ. |
| [bootstrap.py](src/locate/bootstrap.py) | Фабрика `create_app` передаёт репозиторий в интерактор, а интерактор - в роутер. |

Внутри `domain` и `application` используем обычные Python-типы. HTTP-схемы
Pydantic остаются в `presentation/api`, сессии SQLAlchemy - в инфраструктуре.
Технический маршрут `GET /health` возвращает `HealthResponse` без обращения к БД.

### Как проходит регистрация

1. Обработчик `POST /auth/register` проверяет JSON и передаёт логин и пароль
   в `RegisterUserUseCase.execute(login, password)`.
2. `RegisterUserInteractor` хеширует пароль, назначает роль `applicant`
   и вызывает `UserRepository.create_user`.
3. `PostgresUserRepository` записывает пользователя в транзакции. При успехе
   интерактор возвращает ID, и обработчик отвечает `201`. Если логин занят,
   репозиторий возвращает `None`, интерактор поднимает `LoginAlreadyExists`,
   а обработчик отвечает `409`.

Для нового предметного маршрута определяем UseCase и его Interactor. Если сценарию
нужна БД, описываем операцию в `outbound_ports`, реализуем её в `infrastructure`
и связываем зависимости в `create_app`. Для защищённых маршрутов сервер определяет
пользователя по токену, а интерактор проверяет его роль и право на конкретный объект.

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
