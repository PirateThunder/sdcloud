# PRD — sdCloud Public API, MCP и Agent Skill

**Дата:** 2026-12-07
**Статус:** MVP развёрнут на production; REST/OpenAPI/auth/allowlist и installer проверены на стенде без новой LLM-генерации; npm-пакет не опубликован
**Архитектурные ориентиры:** `../piratepress`, `../piratepitch`
**Продуктовый стенд:** `https://sdcloudai.fun`

## 1. Контекст и назначение

sdCloud уже имеет работающий продуктовый контур: email/OTP, беседы, генерацию и
контекстные изменения системно-динамических моделей, неизменяемые версии,
симуляции, Python/Vensim/XMILE-экспорт, AST-сводку и численный анализ равновесий.

Следующий слой — внешние разработчики и ИИ-агенты. Им нужен стабильный способ:

- создать модель из текстового описания;
- задать вопрос или изменить текущую модель в контексте беседы;
- получить canonical ModelDocument и экспорты;
- запустить симуляцию и получить временные ряды;
- получить проверенные model facts и numerical equilibrium analysis;
- сделать это через REST, MCP или агентский skill без знания внутреннего движка.

Проекты-ориентиры подтверждают общий подход: публичный API является отдельным
продуктом, а не случайной публикацией внутренних ручек; MCP — тонкий клиент этого
API, а skill — инструкция по безопасным пользовательским сценариям.

## 2. Цели и не-цели

### Цели

- Единый публичный контракт `/public/v1`, пригодный для curl, SDK и MCP.
- Доступ по отдельным API-ключам, без передачи пользовательского access/refresh token.
- Сохранение ownership, приватности бесед и существующих пользовательских лимитов.
- Идемпотентное создание всех дорогих или долгих операций.
- Публичная OpenAPI-схема только для публичного API, включая production.
- MCP-сервер, позволяющий агенту пройти полный цикл без ручного HTTP-кода.
- Skill с готовыми сценариями для Claude Code, Kimi Code, Cursor и совместимых агентов.
- Воспроизводимая установка MCP и skill одной командой, без sudo и без записи секретов
  в репозиторий или журналы.

### Не-цели первой версии

- Прямой публичный доступ к `generation_core`.
- Своя платёжка, новая валюта или утверждения о billing, которых в продукте нет.
- SDK для нескольких языков до появления реального спроса.
- Публичное управление workers, inference-настройками или внутренними API-ключами.
- Произвольное выполнение Python, произвольный tool code или agent с неограниченным бюджетом.
- Batch API, webhooks, сценарии/sensitivity/calibration и Vensim import как обязательный MVP.
  Они расширяются после стабилизации основного контура, а не блокируют его.
- Замена текущей LLM/pipeline-оркестрации на LangChain/LangGraph ради интеграции.

## 3. Архитектурные границы

```text
Внешний разработчик / curl / SDK / агент
                    │
                    ▼
       api.sdcloudai.fun/public/v1
                    │
             backend: public_api
      API key → user + scopes + limits
                    │
                    ▼
      generation_core: внутренний gen-api
                    │
          PostgreSQL / Redis / workers
```

Жёсткие правила:

1. Внешний клиент никогда не видит внутренний `SERV_API_KEY` и не вызывает gen-api
   напрямую. Backend остаётся единственным владельцем пользовательских операций.
2. Публичный API не является тонким proxy к внутреннему `/api/v1`. Он имеет отдельные
   схемы, ошибки, тесты и правила совместимости.
3. Внутренний `/api/v1` может меняться для frontend; публичный `/public/v1` ломается
   только через новую мажорную версию.
4. Все ресурсы создаются и читаются от имени владельца ключа. Чужой UUID возвращает
   `404 not_found`, а не раскрывает существование объекта.
5. LLM, validators, numerical analysis и exports остаются существующими доменными
   функциями. MCP не дублирует их реализацию.
6. Все операции проходят через текущий backend job lifecycle; MCP polling не заменяет
   очередь, watchdog и recovery.

## 4. Публичные адреса и идентификаторы

| Назначение | Адрес |
|---|---|
| REST base URL | `https://api.sdcloudai.fun/public/v1` |
| Управление ключами | `https://app.sdcloudai.fun/api-keys` |
| Публичная OpenAPI | `https://api.sdcloudai.fun/public/v1/openapi.json` |
| Scalar reference | `https://api.sdcloudai.fun/public/v1/docs` |
| MCP package (предлагаемое имя) | `@sdcloudai/mcp` |
| MCP binary/server name | `sdcloud-mcp` / `sdcloud` |
| Skill name | `sdcloud-system-dynamics` |
| Installer | `https://sdcloudai.fun/install.sh` |
| Env: ключ | `SDCLOUD_API_KEY` |
| Env: нестандартный API origin | `SDCLOUD_API_URL` |

Доступность npm scope `@sdcloudai` проверяется при публикации; PRD не утверждает,
что пакет уже опубликован. До публикации поддерживаются запуск из `mcp/index.js` и
локальный installer.

## 5. API-ключи и авторизация

### 5.1 Формат и хранение

Формат: `sd_<32 url-safe символа>`.

Таблица `api_keys`:

| Поле | Назначение |
|---|---|
| `id` | UUID |
| `user_id` | Владелец, FK users с cascade |
| `name` | Читаемое имя, 1–100 символов |
| `prefix` | Первые 8–12 символов для UI/логов |
| `key_hash` | SHA-256 полного ключа, unique/index |
| `scopes` | `read`, `write`; `write` включает `read` |
| `created_at` | Создание |
| `last_used_at` | Последнее использование, обновляется не чаще одной минуты |
| `revoked_at` | Отзыв; null — активен |

- Полный ключ показывается один раз. В БД, логах, MCP errors и analytics не сохраняется.
- Допускается до пяти именованных ключей на пользователя; создание нового не отзывает
  остальные. Это позволяет разделить локальную разработку, MCP и серверную интеграцию.
- Отзыв немедленно даёт 401. Удаление пользователя удаляет ключи.
- `read` разрешает только безопасные GET и детерминированный facts/equilibrium analysis;
  генерация, изменения, симуляции, retry и управление ключами требуют `write` или JWT.
- Пользовательский JWT не принимается как замена `X-API-Key` на `/public/v1`.

### 5.2 Управление ключами

Управление происходит через существующий authenticated frontend/backend контур:

```text
POST   /api/v1/api-keys
GET    /api/v1/api-keys
DELETE /api/v1/api-keys/{id}
```

Создание требует JWT, валидное имя и scopes. Нельзя создать новый ключ через публичный
API-ключ — так устраняется bootstrap и бесконечное саморазмножение ключей.

Frontend получает страницу `/api-keys` в app Chrome:

- список name/prefix/scopes/created/last_used/revoked;
- создание с явным выбором read/write;
- one-time modal с полным ключом и copy;
- отзыв с подтверждением;
- ссылки на quickstart, MCP config и skill install.

Никаких полных ключей в последующих GET, DOM после закрытия modal, localStorage или
client analytics.

## 6. Общий REST-контракт

### 6.1 Версионирование и совместимость

- Версия находится в пути: `/public/v1`.
- Аддитивные поля и новые endpoints допускаются.
- Изменение типа, удаление поля или новое обязательное поле требуют `/public/v2`.
- Публичные schema и модели проверяются contract snapshot-тестами.
- MCP и skill не обращаются к внутренним путям и не предсказывают необязательные поля.

### 6.2 Идемпотентность

`Idempotency-Key` обязателен на всех POST, создающих generation, simulation, retry или
иную долгую операцию. Допускаются 8–200 ASCII-символов.

- Одинаковый ключ + тот же canonical request → исходный результат без новой операции.
- Первый запрос возвращает 201/202, повтор — 200 и исходный resource.
- Тот же ключ + другой request → 409 `idempotency_conflict`.
- Хранится request hash, response reference, owner и created_at. Гарантированный минимум —
  24 часа; текущая реализация сохраняет идемпотентность на срок жизни ресурса, что строго
  сильнее и исключает повторный запуск после истечения суток.
- Один ключ не может быть переиспользован другим пользователем.
- Ошибки валидации не создают billable/runnable операцию. Для исправленного запроса
  клиент использует новый ключ.
- MCP создаёт UUID автоматически и повторно использует его только при retry того же
  сетевого запроса, а не при новой пользовательской задаче.

### 6.3 Ошибки

Единый конверт:

```json
{
  "error": {
    "code": "invalid_params",
    "message": "description: field is required",
    "retryable": false,
    "details": {"field": "description"}
  }
}
```

`details` необязателен и не содержит stack trace, секреты, SQL или raw provider response.

| HTTP | Коды/применение |
|---|---|
| 400 | `bad_request`, отсутствующий/неверный Idempotency-Key |
| 401 | `unauthorized`, ключ отсутствует/отозван |
| 403 | `forbidden`, недостаточно scope |
| 404 | `not_found`, неизвестный или чужой ресурс |
| 409 | `conflict`, `idempotency_conflict`, неверный lifecycle state |
| 422 | `invalid_params`, `unsupported_capability`, ошибка доменной схемы |
| 429 | `rate_limited`, `active_generations_exceeded`, `active_simulations_exceeded` |
| 500 | `internal_error` без внутренних деталей |
| 502/503 | `generator_unavailable`, `upstream_unavailable` |
| 504 | `operation_timeout` |

Для 429 возвращается `Retry-After`. MCP обязан сохранить его в ошибке и не маскировать
повторными запросами.

### 6.4 Пагинация

GET-списки используют `limit` (default 20, max 100) и `offset`. Сортировка — новые
сначала, если не указано иначе. Ответ:

```json
{"items": [], "total": 0, "limit": 20, "offset": 0}
```

## 7. Ресурсы и endpoints v1

### 7.1 Аккаунт

| Метод | Назначение |
|---|---|
| `GET /me` | `{id, email, scopes, limits}` владельца ключа; без внутренних секретов и billing-вымыслов |

`limits` возвращает фактические публичные лимиты и текущее число активных операций.

### 7.2 Создание модели и беседы

| Метод | Назначение |
|---|---|
| `POST /models:generate` | Одношаговая генерация: создаёт conversation, первое сообщение и generation |
| `POST /conversations` | Создать пустую беседу с optional `title` |
| `GET /conversations` | Список бесед владельца |
| `GET /conversations/{id}` | Метаданные, последняя модель/версия и timestamps |
| `GET /conversations/{id}/messages` | Упорядоченная история сообщений |
| `POST /conversations/{id}/messages` | Вопрос, уточнение или изменение текущей модели |

`POST /models:generate`:

```json
{
  "description": "Создай SIR-модель эпидемии …",
  "assumption_policy": "allow_inferred",
  "title": "SIR epidemic"
}
```

- `description`: 1–20000 символов.
- `assumption_policy`: `allow_inferred` или `require_explicit`.
- `title` необязателен.
- Возвращает 202 и Generation resource.
- Conversation ID возвращается явно для последующих контекстных правок.

`POST /conversations/{id}/messages`:

```json
{
  "content": "Создай новую версию с rho=14, остальное сохрани.",
  "mode": "auto"
}
```

`mode`:

- `auto` — существующий decision pipeline определяет answer/clarify/update;
- `answer` — вопрос о модели, гарантированно не создаёт новую версию;
- `update` — явное изменение, должен создать новую версию либо вернуть безопасную ошибку.

Это позволяет не превращать вопрос в update и наоборот. Clarification не является
моделью и не создаёт версии.

### 7.3 Generation lifecycle

| Метод | Назначение |
|---|---|
| `GET /generations` | История генераций; filter `conversation_id` |
| `GET /generations/{id}` | Статус, стадия, ошибка, результат, usage |
| `POST /generations/{id}/retry` | Повтор только failed/error операции через тот же request |

Generation resource:

```json
{
  "id": "uuid",
  "conversation_id": "uuid",
  "status": "queued",
  "stage": "message",
  "status_url": "/public/v1/generations/uuid",
  "created_at": "…",
  "started_at": null,
  "finished_at": null,
  "result": null,
  "usage": null,
  "error": null
}
```

Статусы: `queued`, `running`, `done`, `error`. Внутренние `submitted` можно маппировать
в `running`, но наружу не создаётся второй набор состояний.

При `done` `result` содержит:

- `kind`: `answer`, `clarification` или `model`;
- `assistant_text`;
- `model_id`, `model_version_id`, `version` при наличии;
- `canonical_model_url` при `kind=model`.

`usage`, если доступен, содержит агрегированные `prompt_tokens`, `completion_tokens`,
`total_tokens`, `reasoning_tokens`, `cost` (только если реально известен), `model` и
`upstream_provider`. Отсутствие usage не является ошибкой и не интерпретируется как
нулевая стоимость. Reasoning text не возвращается.

Retry разрешён только владельцу и только для error. Повторное списание/биллинг не
выдумывается: в текущем продукте его нет. Возвращается новый Generation, связанный с
исходным `retry_of_id`.

### 7.4 Models, versions и exports

| Метод | Назначение |
|---|---|
| `GET /models` | Модели владельца и последние версии |
| `GET /models/{id}` | Метаданные модели и latest_version |
| `GET /models/{id}/versions` | Все версии модели, новые первыми |
| `GET /model-versions/{id}` | Полный canonical document + validation/hash/exports |
| `GET /model-versions/{id}/export?format=json` | Canonical JSON |
| `GET /model-versions/{id}/export?format=python` | `model.py` |
| `GET /model-versions/{id}/export?format=vensim` | `model.mdl` |
| `GET /model-versions/{id}/export?format=xmile` | `model.xmile` |

Exports являются authenticated streaming responses с корректными `Content-Type`,
`Content-Disposition` и `X-Content-Type-Options: nosniff`. Ключ нужен и при скачивании.
Для малых текстовых артефактов signed public URLs не нужны; это осознанное упрощение
v1. Если позже появятся большие бинарные артефакты, добавляются подписанные URL с TTL,
а не бессрочная публичная раздача.

`available_exports` сообщает только реально существующие форматы. Отсутствующий формат
возвращает 409 `export_unavailable`, а не пустой файл.

### 7.5 Симуляции

| Метод | Назначение |
|---|---|
| `POST /model-versions/{id}/simulations` | Запуск существующей версии с SimulationParameters |
| `GET /simulations` | История, optional `model_version_id` |
| `GET /simulations/{id}` | Статус, параметры, engine/method, результат/ошибка |
| `POST /simulations/{id}/retry` | Повтор failed/error |
| `GET /simulations/{id}/export?format=json` | Результат JSON |
| `GET /simulations/{id}/export?format=csv` | CSV временных рядов |

Тело запуска использует существующую схему: engine, integration_method, initial/final
time, time_step, saveper, parameters, stock_initial, input_series, rtol/atol. Public API
не вводит второй набор имён полей.

Результат содержит `time`, `variables`, `engine`, `integration_method`, `fallback_reason`,
`warnings` и `metadata`. Нефинитные значения, несовпадающие длины рядов и неполный horizon
остаются ошибками, а не успешной симуляцией.

### 7.6 Проверенный анализ

| Метод | Назначение |
|---|---|
| `POST /analysis/facts` | Детерминированная AST-сводка по `model_version_id` |
| `POST /analysis/equilibria` | Численный анализ кандидатов в равновесия |

Оба используют canonical document из БД, а не произвольный документ в теле запроса.
Они не создают новых версий и не выдаются за LLM-оценку.

`facts` возвращает model hash, время, stocks/initial, parameters, equations, nonlinear
terms, validation и `is_simulation=false`.

`equilibria` возвращает `status`, `model_hash`, `method`, `equilibria`, `completeness` и
`limitations`. Точка содержит values, residual, eigenvalues и local classification.
`non_autonomous` и `no_equilibria_found` являются содержательными результатами, а не
успешным доказательством устойчивости. Неподдерживаемые возможности возвращают 422
`unsupported_capability`.

Первичная реализация может выполняться коротким внутренним compute-вызовом с ограниченным
временем. Если профилирование покажет превышение request budget, endpoint переводится на
тот же async job lifecycle без изменения семантики результата.

## 8. Квоты и поведение на небольшом VPS

Публичный API не получает отдельные права обходить ограничения пользователя.

Начальные значения:

- 20 mutating POST/мин на ключ;
- 120 GET/мин на ключ;
- не более 2 активных generations на пользователя;
- не более 4 активных simulations на пользователя;
- существующие generation/simulation hourly quotas сохраняются;
- фактическая worker concurrency остаётся конфигурацией инфраструктуры, а не клиента.

Все лимиты возвращаются через `/me`. Превышение — 429 с Retry-After, без скрытого retry
в backend. MCP не создаёт tight polling loop и не игнорирует серверные интервалы.

Базовый polling:

- generation: первый poll через 5 секунд, затем каждые 10–15 секунд;
- simulation: через 2 секунды, затем каждые 3–5 секунд;
- при `Retry-After` ждать указанное время;
- batch выполняется волнами с round-robin, а не независимым tight loop на каждый job.

Отдельная очередь с более низким приоритетом не является обязательной для демо, но
при появлении внешней нагрузки добавляется до открытия публичной регистрации ключей.

## 9. MCP-сервер

### 9.1 Реализация

Каталог `mcp/`:

```text
mcp/
├── index.js
├── package.json
├── package-lock.json
└── README.md
```

- Node.js 20+, ESM, stdio.
- Официальный `@modelcontextprotocol/sdk` и Zod, зафиксированные lockfile.
- Название пакета `@sdcloudai/mcp`, binary `sdcloud-mcp` — после проверки scope.
- `SDCLOUD_API_KEY` обязателен, `SDCLOUD_API_URL` по умолчанию
  `https://api.sdcloudai.fun`.
- Ошибка при отсутствии ключа содержит ссылку на выдачу, но не генерирует ключ.
- Все вызовы идут только в `/public/v1`; внутренние endpoints запрещены.
- MCP stdout зарезервирован за протоколом; диагностика — stderr без ключа/prompt content.
- Возвращаются structured JSON content и человекочитаемая ошибка с `isError=true`.
- Есть healthcheck командой без реальной генерации: `GET /me` и `GET /openapi.json`.
- SIGINT/SIGTERM отменяют ожидание и polling; серверный job при этом не отменяется
  автоматически и не дублируется при перезапуске.

### 9.2 Инструменты

| MCP tool | REST mapping / назначение |
|---|---|
| `get_account` | `GET /me`; ключ, scopes и фактические лимиты без секретов |
| `generate_model` | `POST /models:generate`; одношаговая модель |
| `get_generation` | `GET /generations/{id}` |
| `wait_generation` | Polling + progress notifications; terminal status или timeout |
| `retry_generation` | `POST /generations/{id}/retry`; только после явного согласия |
| `list_conversations` | `GET /conversations` |
| `get_conversation_history` | `GET /conversations/{id}/messages` |
| `send_model_message` | `POST /conversations/{id}/messages` с auto/answer/update |
| `list_models` | `GET /models` |
| `get_model_versions` | `GET /models/{id}/versions` |
| `get_model_version` | `GET /model-versions/{id}` |
| `export_model` | Authenticated export + сохранение в явно указанный output path |
| `run_simulation` | `POST /model-versions/{id}/simulations` |
| `get_simulation` | `GET /simulations/{id}` |
| `wait_simulation` | Polling с ограниченным timeout |
| `export_simulation` | JSON/CSV с сохранением без скрытой перезаписи |
| `get_model_facts` | `POST /analysis/facts` |
| `analyze_equilibria` | `POST /analysis/equilibria` |

Для exports:

- output directory должен быть явным и доступным пользователю;
- имя файла формируется из фиксированного формата, а не из произвольного server path;
- запись выполняется атомарно;
- существующий файл не перезаписывается без `overwrite=true`;
- ошибка записи не вызывает повторную генерацию;
- путь сохранённого файла возвращается пользователю.

### 9.3 Ожидание и ошибки

`wait_generation` по умолчанию ограничен 12 минутами и возвращает текущий статус при
timeout, а не выдаёт его за error самой модели. `wait_simulation` по умолчанию ограничен
2 минутами. Оба соблюдают Retry-After и не делают retry дорогих POST автоматически.

## 10. Agent Skill

### 10.1 Источник и содержимое

Источник: `skills/sdcloud-system-dynamics/SKILL.md`.

Frontmatter:

```yaml
---
name: sdcloud-system-dynamics
description: Generate, inspect, modify, simulate, analyze and export system dynamics models through the sdCloud public API. Use for text-to-SD, CLD/SFD, ODE systems, Lorenz/SIR/predator-prey, model versions, simulations, equilibrium analysis and Python/Vensim/XMILE export. Prefer the sdcloud MCP server when installed. Docs: https://api.sdcloudai.fun/public/v1/docs
---
```

Skill — playbook, а не вторая полная копия OpenAPI. Обязательные разделы:

1. Получение ключа и запрет его выдумывать/сохранять в репозиторий.
2. Предпочтение MCP при установленном сервере; curl fallback.
3. Создание первой модели и получение generation ID.
4. Polling без tight loop и обработка timeout без повторного POST.
5. Вопросы без изменения модели (`mode=answer`).
6. Изменения через новую версию (`mode=update`) и проверка diff.
7. Симуляция и чтение временных рядов.
8. Authenticated export и безопасное сохранение файлов.
9. AST facts и numerical equilibria с явными ограничениями.
10. Ошибки 401/404/409/422/429/504 и правила восстановления.
11. Batch-волны, общие лимиты и отсутствие автоматических повторов failed операций.
12. Проверка usage и отсутствие выдуманных costs/научных выводов.

Готовые сценарии:

- SIR или predator-prey с нуля;
- Lorenz → rho=14 → новая версия → симуляция → export;
- Lorenz с forcing и корректный `non_autonomous` результат анализа;
- сравнение версий по canonical documents, а не по текстовой истории;
- batch нескольких описаний с ограничением активных задач.

Skill обязан говорить пользователю, если выполнена только структурная проверка, а не
численная симуляция или независимая научная оценка.

## 11. Установка и распространение

### 11.1 Структура

```text
mcp/                                  # исходники и lockfile
skills/sdcloud-system-dynamics/       # SKILL.md
frontend/public/install.sh            # installer
scripts/sync-agent-distribution.sh    # сборка публичного дистрибутива
```

Перед frontend build `sync-agent-distribution.sh` копирует фактические версии MCP и
skill в публичный `frontend/public/sdcloud/`, проверяет SHA-256 и versions. Не должно
быть двух вручную поддерживаемых SKILL.md или несовпадающих MCP package versions.

### 11.2 Installer

```bash
curl -fsSL https://sdcloudai.fun/install.sh | bash
```

С поддержкой ключа:

```bash
curl -fsSL https://sdcloudai.fun/install.sh | SDCLOUD_API_KEY=sd_... bash
```

Installer:

- проверяет curl и Node 20+;
- использует только `$HOME/.sdcloud/mcp` и выбранные skill-каталоги;
- не требует sudo;
- использует `npm ci --omit=dev` по lockfile, а не незафиксированный latest install;
- устанавливает skill через доступный skills CLI с fallback на ручную копию;
- регистрирует MCP в Claude Code только при явно переданном ключе;
- не выводит ключ в лог и не записывает его в новый общедоступный файл;
- даёт ручной JSON для Kimi Code/Claude Desktop/Cursor;
- показывает, какие файлы и конфиги были изменены;
- допускает повторный запуск и сообщает об обновлении, не удаляя чужие файлы.

Документация дополнительно предупреждает, что передача секрета в командной строке может
сохраниться в shell history; безопаснее использовать environment/agent secret store.
Installer не должен скрывать этот риск.

## 12. Документация и OpenAPI

### 12.1 Публичная схема

Production backend сейчас отключает общий OpenAPI. Поэтому `/public/v1/openapi.json`
формируется отдельно из публичного route registry и не включает:

- `/api/v1`;
- внутренние gen-api paths;
- auth/session management;
- workers/admin/system routes;
- внутренние поля и секреты.

`/public/v1/docs` отображает Scalar на эту схему. Публичность docs не означает
публичный доступ к защищённым ресурсам: все операции всё равно требуют ключ.

### 12.2 Документация

Первый выпуск не требует отдельного Docusaurus:

- Scalar — полный reference;
- `mcp/README.md` — установка и все MCP-инструменты;
- skill — agent scenarios;
- frontend `/developers` — короткий quickstart, получение ключа и ссылки;
- `README.md` и `CHANGELOG.md` — статус и совместимость.

Если количество гайдов вырастет, docs-сайт появляется отдельным этапом, а не дублирует
схему вручную. Документация обновляется в том же изменении, что и публичный контракт.

## 13. Наблюдаемость и аналитика

Разрешённый `X-SdCloud-Client: mcp` или `skill` используется только для метрик канала.
Любые другие значения игнорируются/нормализуются; заголовок не меняет права и лимиты.

Сохраняются:

- channel, generation/simulation/core job IDs;
- key prefix, но не ключ;
- owner, lifecycle status, stage, latency и error code;
- model, upstream provider, token usage и reasoning token count;
- число active operations, 429 и queue delay.

По умолчанию prompt content, reasoning text, API key, refresh token и raw provider
responses в analytics не попадают. MCP не отправляет собственную скрытую телеметрию.

Метрики запуска:

- созданных ключей → первая успешная операция;
- доля успешных generations/simulations;
- повторы из-за сети и число предотвращённых дублей;
- latency по стадиям и стоимость, если известна;
- MCP install/healthcheck errors;
- активные ключи за 7/30 дней, а не только суммарное число.

## 14. Тестирование и критерии приёмки

### 14.1 Contract/security tests

- Ключ создаётся по JWT, показывается один раз и хранится только как hash.
- Read-only key не может создать/изменить/симулировать/повторить операцию.
- Revoked/unknown key получает 401; чужой ресурс — 404.
- Пользовательский JWT не заменяет X-API-Key на публичном namespace.
- Все POST требуют валидный Idempotency-Key; replay не создаёт новую операцию.
- Изменённый payload при том же ключе даёт 409.
- Ошибки имеют единый конверт и не раскрывают stack/SQL/secrets/raw LLM output.
- Rate limits и active quotas работают, Retry-After присутствует.
- Публичная схема не содержит внутренних paths; exports требуют владения.
- Неподдерживаемый numerical analysis не возвращает выдуманные равновесия.
- Модельный ответ `answer` не создаёт версии; `update` создаёт ровно одну версию.

### 14.2 MCP/skill tests

- `tools/list` содержит все заявленные tools с валидными схемами.
- Отсутствие ключа даёт понятную ошибку без протокольного мусора в stdout.
- Mock REST проверяет create/poll/wait/export/retry и все коды ошибок.
- Timeout wait не повторяет POST и возвращает текущий статус.
- SIGINT останавливает ожидание без дублирования заказа.
- Export не перезаписывает существующий файл без явного разрешения.
- Installer работает повторно в чистой временной HOME без sudo.
- Skill содержит актуальные URLs, MCP names и polling/idempotency правила.

### 14.3 Сквозная приёмка

1. Пользователь создаёт read/write ключ через app UI.
2. Через MCP агент создаёт Lorenz и получает canonical model.
3. Через `send_model_message` создаёт новую версию с rho=14 и проверяет, что изменился
   только запрошенный параметр.
4. Запускает симуляцию и получает конечные временные ряды.
5. Получает model facts и equilibrium analysis; отсутствие симуляции не выдаётся за неё.
6. Скачивает Python/Vensim/XMILE и CSV.
7. Повторяет запрос с тем же Idempotency-Key и получает исходную операцию без дубля.
8. Проверяет usage в Generation и безопасную ошибку для другого пользователя.
9. Повторяет установку skill/MCP в чистой среде и проходит healthcheck.
10. Production smoke выполняется с явно выбранной ограниченной операцией; тестовый
    набор по умолчанию использует fixtures и не тратит LLM-бюджет.

## 15. Этапы реализации

| Этап | Скоуп | Готовность |
|---|---|---|
| 0. Contract foundation | schemas, error envelope, public route registry, fixtures, snapshot tests | Реализовано локально |
| 1. API keys + read API | key model/migration, UI, scopes, auth, `/me`, read models/versions/exports | Реализовано; миграция проверена на временной БД |
| 2. Write API + analysis | generate/messages/generations, simulations, retry, facts/equilibria, quotas/idempotency | Полный REST lifecycle проходит fixture E2E |
| 3. Public docs + production | filtered OpenAPI, Scalar, Caddy policy, `/developers`, public smoke | Развёрнуто; health/ready, OpenAPI/docs, 401/404 и installer проверены на production |
| 4. MCP + skill + installer | tools, waiting/progress, file export, README, skill, distribution sync | Реализовано; mock MCP E2E и чистая установка проверены |
| 5. Опциональные расширения | webhooks, SDK, batch, scenarios/sensitivity/calibration/import, signed large downloads | Только после реального спроса |

Оценка этапов 0–4 — примерно 7–12 рабочих дней при использовании существующих
backend/core функций. Это не обещание срока и не повод ослаблять security/contract tests.

## 16. Риски и правила смягчения

- **Злоупотребление ключами/LLM-расходами** → write scope, квоты, active limits,
  rate limiting, мониторинг и ручное расширение лимитов.
- **Деградация пользовательского контура** → ограничение активных задач, затем отдельный
  приоритет/очередь до публичного масштабирования.
- **Случайная публикация внутреннего API** → отдельный public registry, schema snapshot,
  Caddy allowlist и отсутствие proxy напрямую к gen-api.
- **Дубли из-за retries агента** → обязательная идемпотентность и запрет повторных POST
  при timeout ожидания.
- **Научно неверный текст агента** → deterministic facts/analysis, ссылки на model hash,
  явные ограничения, никаких автоматических выводов вне verified context.
- **Утечка ключей в установщике/логах** → hash-only backend, one-time UI, no stdout secret,
  предупреждение о shell history и agent secret store.
- **Разъезжание API/MCP/skill** → общая схема, mapping tests, distribution sync и
  единый version/changelog процесс.
- **Лишние зависимости** → тонкий MCP-клиент, никакого LangChain/LangGraph только ради
  транспорта; доменная логика остаётся в generation_core.

## 17. Открытые вопросы и решения по умолчанию

| Вопрос | Решение по умолчанию |
|---|---|
| Нужен ли billing? | Нет в v1; нельзя показывать выдуманные балансы. Usage — наблюдение, не тарификация |
| Нужны ли signed URLs? | Нет для текущих текстовых exports; добавить при больших файлах или внешней раздаче |
| Нужны ли SDK? | Не до появления минимум трёх регулярных внешних пользователей |
| Нужны ли webhooks? | После первого реального сценария, где polling является ограничением |
| Нужны ли batch/scenarios/sensitivity/calibration? | Через тот же lifecycle позже, не в ущерб core API |
| Нужен ли agent framework? | Нет для MCP transport; отдельный copilot выбирается по своим требованиям |
| Публичная выдача неограниченных ключей? | Нет; до нагрузочной проверки возможны ручная активация/расширенные лимиты |

## 18. Определение готовности первого публичного выпуска

Выпуск готов только тогда, когда одновременно:

1. Публичный REST API проходит полный lifecycle на тестовом и production-контуре.
2. Нет прямого доступа к generation_core или внутреннему секрету.
3. API-ключи, scopes, ownership, idempotency, quotas и ошибки покрыты тестами.
4. Публичная OpenAPI содержит только разрешённый контракт.
5. MCP и skill установлены в чистой среде и проходят сценарий от генерации до export.
6. Agent не дублирует операции при timeout и не выдаёт непроверенные вычисления за факты.
7. Usage, latency и ошибки доступны для эксплуатации без сохранения секретов/reasoning text.
8. README, MCP README, skill и CHANGELOG указывают одинаковые адреса и фактические лимиты.
9. Все стандартные core/backend/frontend checks и production build проходят.
10. Нет заявлений о billing, SDK, webhooks, SLA или независимой научной оценке, которые
    фактически не реализованы.
