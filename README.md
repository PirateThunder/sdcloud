# sdCloud

AI-ассистент для системной динамики: превращает текстовое описание системы в
модель с переменными, уравнениями, CLD/SFD-диаграммами и численными симуляциями.
Поддерживает контекстную беседу, версии моделей, сценарии, sensitivity analysis,
calibration и экспорт в открытые форматы.

Монорепозиторий состоит из независимого движка генерации, продуктового backend и
браузерного интерфейса. Текущая версия — **0.7.0**; production развёрнут на
**https://sdcloudai.fun** с HTTPS, SMTP/OTP и Qwen4 через OpenRouter. Нагрузочное и
долговременное reliability-тестирование не проводилось.

## Возможности

- Генерация системно-динамических моделей из текстового описания через LLM.
- Typed component builder для систем вне библиотеки archetypes: first-order переходы,
  условные и scheduled flows, очереди, задержки и полиномиальные ODE с выводом units.
- Opt-in lexical RAG на проверенных ComponentPlan-примерах, без vector DB; по умолчанию выключен.
- Controlled evaluation: direct baseline, typed pipeline без repair и полный pipeline;
  парная статистика с учётом prompt clusters. Отдельный reference protocol проверяет
  структуру, ОДУ, units, коэффициенты и траектории без обязательной экспертной разметки.
  Blind expert export остаётся необязательным расширением для открытых описаний.
  Протоколы и offline fixtures описаны в [generation_core/README](generation_core/README.md).
- Stocks, flows, auxiliaries, constants, typed AST, проверка units и топологии.
- Контекстный чат: вопросы о модели, уточнения и изменения текущей версии. Широкие
  запросы фактов используют детерминированную AST-сводку; равновесия и собственные
  значения вычисляются численным инструментом с явными ограничениями, а не генерируются LLM.
- CLD/SFD, поиск петель обратной связи и просмотр уравнений в LaTeX.
- Симуляции через PySD/SciPy с сохранением истории и экспортом CSV.
- Сценарии, sensitivity analysis, calibration, импорт Vensim/XMILE и экспорт
  Python/Vensim/XMILE.
- Регистрация и вход по email/OTP; гостевого доступа нет.
- Приватные беседы, модели, неизменяемые версии и запуски симуляций.
- Публичный `/public/v1`: API keys со scopes, контекстные `auto|answer|update`, экспорты,
  facts/equilibria, OpenAPI/Scalar и ограничения частоты/активных задач.
- MCP-сервер на Node 20+ с 18 tools, skill `sdcloud-system-dynamics` и installer без sudo.
  Код и локальные контрактные проверки готовы; production rollout и npm-публикация не выполнялись.

## Состав

| Каталог | Назначение | Стек | Документация |
|---|---|---|---|
| `generation_core/` | Движок генерации, симуляции и анализа; CLI и внутренний REST API | Python 3.13, FastAPI, PySD, SciPy, PostgreSQL, Redis, Taskiq | [README](generation_core/README.md) · [PRD](generation_core/PRD.md) |
| `backend/` | Пользователи, email/OTP, беседы, модели, версии и запуски симуляций | Python 3.13, FastAPI, SQLAlchemy, PostgreSQL, Redis, Taskiq | [README](backend/README.md) |
| `frontend/` | Лендинг, рабочее пространство, API keys и developers quickstart | Next.js 16, React 19, TypeScript, Bun, FSD, Tailwind CSS | [README](frontend/README.md) |
| `mcp/` | MCP stdio interface к публичному API | Node 20+, официальный MCP SDK, Zod | [README](mcp/README.md) |
| `skills/` | Исходник агентского playbook | Agent Skills | [SKILL](skills/sdcloud-system-dynamics/SKILL.md) |

Дополнительные документы:

- [PRD.md](PRD.md) — требования, архитектура и критерии приёмки всего продукта.
- [PRD-public-api.md](PRD-public-api.md) — контракт публичного REST API, API keys/scopes,
  MCP-сервера, agent skill, установщика и критериев приёмки. MVP реализован локально;
  production rollout и npm-публикация отдельно не выполнялись.
- [CHANGELOG.md](CHANGELOG.md) — история заметных изменений.
- [.env.example](.env.example) — шаблон конфигурации без реальных секретов.
- [evaluation/controlled-local-qwen3.json](evaluation/controlled-local-qwen3.json) —
  манифест controlled ablation локальной 8B: 216 случаев и парная статистика.
- [evaluation/controlled-local-qwen3-30b.json](evaluation/controlled-local-qwen3-30b.json) —
  аналогичная серия Qwen3-30B-A3B-Q4_K_M на том же pipeline и corpus.
- [evaluation/controlled-local-qwen3-model-cluster-reanalysis.json](evaluation/controlled-local-qwen3-model-cluster-reanalysis.json) —
  парное сравнение 8B/30B с точной cluster sign-flip permutation; различия full
  pipeline статистически не значимы. Независимая экспертная разметка не проводилась
  и не требуется для объективного reference-based протокола.
- [evaluation/posthoc-stratified-analysis.json](evaluation/posthoc-stratified-analysis.json) —
  описательный post-hoc анализ archetype / явные ОДУ / components и pattern shortcut;
  не новый controlled benchmark. Исходные strata и checksums —
  [posthoc-strata-v1.json](evaluation/posthoc-strata-v1.json) и
  [methodological-reanalysis.sha256](evaluation/methodological-reanalysis.sha256).
- [evaluation/reference-protocol-fixture-smoke.json](evaluation/reference-protocol-fixture-smoke.json) —
  source-backed reference protocol, шесть ветвей и offline fixture smoke без LLM/GPU;
  не содержит результатов качества реальной модели.
- [evaluation/controlled-local-qwen3-model-comparison.json](evaluation/controlled-local-qwen3-model-comparison.json) —
  историческая case-level McNemar статистика; для выводов используются новые
  `cluster_permutation_holm_pvalue` из cluster reanalysis.
- [evaluation/release-0.6.2.json](evaluation/release-0.6.2.json) — релизный манифест:
  archives, hardening, expert handoff, production smoke и внешние блокеры.
- [evaluation/production-qwen4-lorenz-case.json](evaluation/production-qwen4-lorenz-case.json) —
  source-backed uncontrolled production case: deployment, Qwen4, Generation/Job IDs, hashes,
  timings, semantic diffs, narrative review и verified-chat usage; не confirmatory benchmark.
- [evaluation/post-benchmark-hardening.json](evaluation/post-benchmark-hardening.json) —
  targeted regression без LLM/GPU, не новый benchmark.
- [evaluation/controlled-local-qwen3-artifacts.sha256](evaluation/controlled-local-qwen3-artifacts.sha256)
  и [evaluation/expert-review-packages.sha256](evaluation/expert-review-packages.sha256) —
  контрольные суммы архивов владельца и публичного экспертного пакета.
- [paper/main.tex](paper/main.tex) — исходники магистерской работы в LaTeX;
  собранные PDF и локальные инструменты не коммитятся.
- [paper/articles/hybrid-sd-generation/main.tex](paper/articles/hybrid-sd-generation/main.tex) —
  англоязычная статья о hybrid constrained generation и bounded repair на controlled
  results. PDF собирается в `build/main.pdf`; каталог `build/` исключён из Git.

## Архитектура

```text
Браузер
   │ same-origin /api/*
   ▼
frontend :56556
   │ HTTP rewrites
   ▼
backend back-api :61230 ───────────────► back-db / PostgreSQL
   │                                           back-redis / Redis
   │ HTTP + X-API-Key + Idempotency-Key        back-worker
   ▼                                           back-watchdog / scheduler
generation_core gen-api :58312 ──────────► gen-db / PostgreSQL
                                              gen-redis / Redis
                                              gen-worker
                                              gen-watchdog
```

Основные границы:

- frontend обращается только к backend;
- backend обращается к generation_core только по HTTP, без импорта его кода;
- backend и generation_core имеют отдельные PostgreSQL, Redis и миграции;
- длительные задачи выполняют workers, а не HTTP-запросы;
- generation_core — внутренний сервис, а не публичный API конечных пользователей.

## Публичный API и агенты

Целевой REST base — `https://api.sdcloudai.fun/public/v1`; reference —
`https://api.sdcloudai.fun/public/v1/docs`. Управление ключами находится в приложении на
`/api-keys`, краткий quickstart — `/developers`. Полный ключ показывается один раз, а в БД
сохраняется SHA-256. Для всех POST нужен `Idempotency-Key`; повтор не создаёт новую операцию.

```bash
# После получения ключа и запуска соответствующего backend:
curl -sS https://api.sdcloudai.fun/public/v1/me \
  -H "X-API-Key: $SDCLOUD_API_KEY"

# Локальная установка MCP из репозитория:
cd mcp && npm ci --ignore-scripts
SDCLOUD_API_KEY=... npm run healthcheck

# MCP + skill в $HOME:
curl -fsSL https://sdcloudai.fun/install.sh | bash
```

Эти production URL опубликованы в 0.7.0. `@sdcloudai/mcp` не опубликован в npm;
прямой доступ к внутреннему generation_core не предоставляется.
Подробности — [MCP README](mcp/README.md) и [skill](skills/sdcloud-system-dynamics/SKILL.md).

## Быстрый старт

Требуются Docker с Docker Compose. Для разработки без Docker — Python 3.13,
uv и Bun; подробности есть в README модулей.

```bash
git clone git@github.com:PirateThunder/sdcloud.git
cd sdcloud
cp .env.example .env
```

Перед запуском выберите режим LLM в `.env`:

- `LLM_PROVIDER=openrouter` — реальная генерация; задайте
  `OPENROUTER_API_KEY`. Пример использует `qwen/qwen3-30b-a3b-instruct-2507`;
  `OPENROUTER_MODEL` в существующем `.env` имеет приоритет над default;
- `LLM_PROVIDER=fixture` — заготовленные ответы для воспроизводимых проверок,
  а не полноценный чат и не генератор произвольных моделей.

Запуск всего стека:

```bash
docker compose up --build -d
docker compose ps

curl http://127.0.0.1:58312/ready   # generation_core
curl http://127.0.0.1:61231/ready   # backend
```

Откройте **http://127.0.0.1:56556**. В локальном режиме
`BACK_EMAIL_DEV_CODE=1` код входа возвращается в ответе запроса OTP и показывается
в интерфейсе; SMTP для разработки не обязателен. Не включайте этот режим в production.

### Локальный деплой с поддоменами

`docker-compose.local.yml` добавляет HTTP-only Caddy по образцу production-маршрутизации.
Прямые порты разработки сохраняются, а единый вход использует порт 8080:

```bash
deploy/check-local.sh
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build -d
```

| Адрес | Назначение |
|---|---|
| `http://localhost:8080` | Лендинг |
| `http://app.localhost:8080` | Кабинет; `/` ведёт на `/chat` |
| `http://api.localhost:8080/ready` | Backend readiness |
| `http://www.localhost:8080` | Редирект на лендинг |

Поддомены `.localhost` обычно резолвятся в loopback автоматически; иначе добавьте
`app.localhost`, `api.localhost` и `www.localhost` с адресом `127.0.0.1` в hosts.
`LOCAL_HTTP_PORT` меняет внешний порт; при его смене также обновите локальные origins
в `BACK_CORS_ORIGINS`. Для остановки этого варианта используйте оба `-f` из команды
запуска и `down` без `-v`, чтобы не удалить базы.

Полезные команды:

```bash
docker compose logs -f back-api back-worker gen-api gen-worker
docker compose up --build -d          # пересборка после изменений
docker compose down                   # остановка без удаления томов БД
```

## Локальная LLM без облака

Опциональный vLLM-контур рассчитан на NVIDIA GPU с 24 GB VRAM и NVIDIA Container
Toolkit. По умолчанию используется `QuantTrio/Qwen3-VL-30B-A3B-Instruct-AWQ` с
контекстом 16384; модель и параметры GPU меняются через `VLLM_*` в `.env`.

```bash
# В .env: LLM_PROVIDER=local. OPENROUTER_API_KEY не нужен.
docker compose -f docker-compose.yml \
  -f generation_core/docker-compose.local-llm.yml up --build -d

curl http://127.0.0.1:8000/v1/models
curl http://127.0.0.1:58312/ready
```

Внутри Docker generation_core обращается к `http://vllm:8000/v1`. Первая загрузка
весов требует сети либо заранее заполненного `${HF_HOME:-~/.cache/huggingface}` и может
занимать десятки минут; ожидание healthcheck настраивается через
`VLLM_HEALTH_START_PERIOD=1800s`. После этого inference выполняется локально. Для уже запущенного OpenAI-compatible
сервера используйте `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL` и при необходимости
`LOCAL_LLM_API_KEY`. Подробности — в [generation_core/README](generation_core/README.md).

### Динамический 8B/30B режим (opt-in)

Для local provider можно включить `LLM_DYNAMIC_ROUTING=1`. Worker измеряет свободную VRAM
через `nvidia-smi` при каждой новой генерации и выбирает 30B при достаточном запасе, иначе 8B.
Настройки `LOCAL_LLM_LARGE_*`, `LOCAL_LLM_SMALL_*`, `LLM_LARGE_MIN_FREE_MIB` и
`LLM_DYNAMIC_LOCAL_FALLBACK` описаны в `.env.example`. Модель не меняется посреди одной
генерации: временный сбой provider повторяет весь request на другой модели, а ошибки JSON,
схемы и семантики не маскируются fallback. Маршрут и причина попыток видны в manifest и
`routing.json`; облачный fallback требует отдельного `LLM_DYNAMIC_CLOUD_FALLBACK=1`.

`generation_core/docker-compose.local-llm-dynamic.yml` — необязательный пример двух endpoints.
Он не является доказательством одновременного размещения на 24 GB: текущая 30B VL AWQ после
инициализации занимает около 20,6 GiB, а попытка уменьшить её долю до 0,73 не оставила KV-cache.
На RTX 5090 24 GB проверка выполнена последовательно; для одновременного режима нужны другие
веса, больше VRAM или несколько GPU. 30B запускается через vLLM, а 8B Q4_K_M — через llama.cpp:
vLLM 0.30.0 не поддерживает GGUF loader. Подробности и ограничения — в README движка.

## Порты

Публикуемые порты привязаны к `127.0.0.1`.

| Порт | Сервис |
|---|---|
| `56556` | frontend; изменяется через `FRONTEND_HOST_PORT` |
| `61231` | backend; изменяется через `BACK_HOST_PORT` |
| `58312` | generation_core REST API; изменяется через `GEN_HOST_PORT` |

PostgreSQL и Redis доступны только внутри Docker-сети. Внутри сети frontend,
backend и generation_core используют порты `54733`, `61230` и `58312` соответственно.

## Разработка и проверки

Команды выполняются из каталога соответствующего модуля.

| Модуль | Тесты | Линт / типы / сборка |
|---|---|---|
| `generation_core/` | `uv run pytest` | `uv run ruff check .` |
| `backend/` | `uv run pytest` | `uv run ruff check .` |
| `frontend/` | `bun run test` | `bun run lint`, `bunx tsc --noEmit`, `bun run build` |
| `mcp/` | `npm test` | `node --check index.js`, `npm ci` по lockfile |

Браузерные E2E-тесты frontend требуют работающий стек с локальным OTP и собранное
приложение:

```bash
cd frontend
bun run build
bun run test:e2e
```

Playwright использует уже запущенный `127.0.0.1:56556` либо сам поднимает
production-сервер frontend. Backend и generation_core при этом должны быть доступны.
Для полного Docker E2E сначала выполните `LLM_PROVIDER=fixture docker compose up --build -d`
и дождитесь `/ready` backend (`61231`) и core (`58312`). `NEXT_PUBLIC_LLM_PROVIDER`
встраивается при production build, поэтому смены runtime env без пересборки недостаточно.
После проверки верните прежний provider повторной production-сборкой.

## Конфигурация и секреты

- Корневой `.env` — источник локальной конфигурации для Docker Compose. Он исключён из Git.
- `deploy/production.env` — отдельный источник production-конфигурации; шаблон —
  `deploy/production.env.example`. Реальный файл также исключён из Git и Docker context.
- Не помещайте ключи OpenRouter, SMTP-пароли и production-секреты в `.env.example`,
  `deploy/production.env.example`, Dockerfile, исходники или журнал.
- `SERV_API_KEY` защищает внутренний generation_core API; backend получает то же
  значение через `BACK_GENERATOR_API_KEY` в Compose.
- Для настоящей отправки писем настройте `BACK_SMTP_*`; иначе используйте только
  локальный dev-режим OTP.
- `work/`, `work_api/`, `out/`, результаты тестов и локальные симуляции не коммитятся.

## Production: sdcloudai.fun

`docker-compose.production.yml` добавляет Caddy с автоматическим HTTPS, healthchecks,
resource limits и log rotation. Dev OTP отключён, backend требует непустые JWT/OTP
secrets, SMTP host и sender. Наружу доступны только порты 80/443; `gen-api` остаётся
внутренним сервисом и не имеет публичного поддомена.

Маршрутизация `deploy/Caddyfile`:

| Домен | Назначение |
|---|---|
| `sdcloudai.fun` | Лендинг; `/login`, `/chat`, `/models` ведут на app-поддомен |
| `www.sdcloudai.fun` | Постоянный редирект на apex |
| `app.sdcloudai.fun` | Email/OTP и рабочее пространство; `/` ведёт на `/chat` |
| `api.sdcloudai.fun` | Только `/public/*`, `/health`, `/ready`; публичные OpenAPI/Scalar на `/public/v1`, внутренние `/api/*` возвращают 404 |

Перед запуском создайте A-записи для `sdcloudai.fun`, `www.sdcloudai.fun`,
`app.sdcloudai.fun` и `api.sdcloudai.fun` на IP VPS. При использовании IPv6 также
нужны корректные AAAA-записи. Откройте 80/443, не публикуйте PostgreSQL и Redis.

1. Создайте защищённый production env-файл:

```bash
cp deploy/production.env.example deploy/production.env
chmod 600 deploy/production.env
```

2. Заполните все пароли и секреты, `SDCLOUD_TLS_EMAIL` и `BACK_SMTP_*`. Для OpenRouter
   нужны `LLM_PROVIDER=openrouter` и `OPENROUTER_API_KEY`. Домены и CORS уже заданы
   в шаблоне; при изменении `deploy/Caddyfile` их нужно изменить согласованно.
3. Выполните preflight без запуска сервисов и ACME-запросов, затем поднимите стек:

```bash
deploy/check-production.sh
docker compose --env-file deploy/production.env \
  -f docker-compose.yml -f docker-compose.production.yml up --build -d
docker compose --env-file deploy/production.env \
  -f docker-compose.yml -f docker-compose.production.yml ps
```

Caddy автоматически выпускает и продлевает сертификаты после корректной настройки DNS.
После изменения Caddyfile нужно пересоздать proxy, поскольку файл примонтирован в контейнер:

```bash
docker compose --env-file deploy/production.env \
  -f docker-compose.yml -f docker-compose.production.yml \
  up -d --force-recreate proxy
```

Обновление стенда выполняется повторным `up --build -d` после `git pull`. Перед обновлением
сделайте backup. Если env-файл находится в другом месте, передайте его путь через
`SDCLOUD_ENV_FILE` скриптам и через `--env-file` Docker Compose.

Резервное копирование обеих PostgreSQL-баз:

```bash
deploy/backup.sh
# Или другой каталог: deploy/backup.sh /path/to/backups
```

Скрипт создаёт timestamped custom-format dumps и SHA-256 в `backups/` (gitignored),
не удаляя старые копии. Храните копии и `deploy/production.env` независимо и защищённо.
Восстановление проверяйте на отдельном окружении перед production-заменой.

Реальный VPS deployment, DNS/ACME и Beget SMTP-доставка выполнены. Публичный E2E
подтвердил OTP/refresh/logout, беседу, генерацию, модель, exports и симуляцию; после
verified-chat обновления также проверены AST/numerical responses и usage artifacts.
В 0.7.0 дополнительно проверены public REST/OpenAPI/docs, access policy, key-management/login
routes и однострочная установка MCP/skill в чистый HOME; новая LLM-генерация не запускалась.
Это один демонстрационный стенд, а не нагрузочный или долговременный reliability-тест.

## Текущие ограничения

- Реальный 30B-инференс проверен на RTX 5090 Laptop 24 GB под WSL2: CLI generate/simulate,
  REST jobs и продуктовый чат работают; качество зависит от конкретного запроса и модели.
- Качество генерации сложных моделей зависит от LLM; bounded repair и semantic checks
  могут отклонить модель вместо возврата некорректного результата.
- Текущий local benchmark 26×3 (78 cases) достиг 98,7% по всем метрикам; held-out 16×3
  достиг 97,9% executable/semantic и 95,8% behavior на RTX 5090 с локальной 30B.
  Исходный OpenRouter 26×3 достиг 94,87%; confirmation v16 — 95,83%/93,75%,
  validation v13 — 100%. Эти результаты относятся к известным archetypes.
- Independent corpus из 14 новых предметных областей не совпадает с archetype metrics.
  Полный v6 (`out/benchmark-openrouter-independent-14x3-v6.json`) достиг 90,48%
  executable/semantic/behavior при repair rate 26,19%; targets 90/85/85% пройдены
  на этом corpus. FitzHugh остался 0/3, transport 2/3, поэтому универсальная
  стабильность не заявляется. Отдельный confirmation 10×3 (`out/benchmark-openrouter-independent-confirmation-10x3-v3.json`)
  достиг 96,67% executable/semantic и 90% behavior при repair rate 16,67%. Targets пройдены,
  но nonlinear recovery имеет 2/3 executable и 1/3 behavior, а two-stage heating — 2/3 behavior.
- В версии 0.5.0 добавлены deterministic explicit ODE builder, missing-stock
  restoration, conservative delay-composition validation и нормализация inferred time settings.
  Regression acceptance2/blind достиг 100%; acceptance3 v6 и acceptance4 v5 также достигли 100%
  executable/semantic/behavior/graph (24/24 и 18/18). Независимый acceptance4 v1 ранее подтвердил
  100% на новых описаниях. Универсальная стабильность не заявляется: отдельные LLM-ответы
  могут исчерпать bounded repair и быть отклонены вместо возврата некорректной модели.
- Внешний SDXorg corpus зафиксирован отдельно от LLM metrics: 154 Vensim-файла,
  148 с эталоном, **63 imported, 63 simulated, 62 matched** при неизменных `rtol=1e-3`
  и `atol=1e-5`. Поддерживаются dimensions, indexed references, numeric multidimensional
  и partial arrays, element-specific stock derivatives, aliases/subranges, `:EXCEPT:` и
  ограниченные expression/stock/local/nested macros. Rössler — отдельный numerical
  compatibility case: эталонный Euler float32 совпадает во всех 9603 stock-точках;
  обычный float64 имеет 52 точки возле нуля вне допуска. Основной solver не переключался.
- Текущая локальная 30B на RTX 5090: acceptance2 — 95,83%, acceptance3 — 100% executable/semantic
  и 87,5% behavior, acceptance4 — 100% по всем метрикам. Пороги 90/85/85 выполнены;
  остаточные ошибки composition/topology не скрываются.
- Qwen3-8B-Q4_K_M проверен на 70 cases: 72,86% executable/semantic и 71,43% behavior.
  Целевые показатели не достигнуты, поэтому стабильная замена 30B не подтверждена.
  14B и дополнительные live robustness/long-context отложены; vLLM после 8B остановлен.
- В сопоставимом controlled ablation на одном pipeline full 30B-A3B-Q4_K_M достиг
  **98,61% executable, 90,28% semantic и 88,89% behavior** (216 случаев), а full 8B —
  94,44%/87,50%/84,72%. Парная разница 30B − 8B не статистически значима: для behavior
  +4,17 п.п., CI [−1,39; 11,11], Holm p=1,0. Это сравнение dense 8B и MoE 30B-A3B,
  а не изолированный эффект размера. Человеческая разметка не использовалась;
  reference-based выводы не требуют её и не заявляют свободную семантическую оценку.
  После 30B evaluation-сервер и monitor остановлены, временные контейнеры удалены.
- Редактор CLD/SFD и автоматическая симуляция после каждой генерации не входят
  в текущую версию.

## Версионирование

Используется `MAJOR.MINOR.PATCH`; до публичного запуска — версии `0.x`.
Заметные изменения добавляются в [CHANGELOG.md](CHANGELOG.md), а версии модулей
обновляются синхронно. Формат сообщений коммитов: `x.y.z - что сделано`.
