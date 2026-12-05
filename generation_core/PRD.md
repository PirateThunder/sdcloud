# PRD: sdCloud Generation Core 2.0

**Статус:** этапы 0–4, hardening 0.2.2, typed component generation 0.3.0, explicit ODE/composition hardening 0.4.0, structural/Vensim/RAG hardening 0.5.0, controlled evaluation/dynamic routing 0.6.0, evaluation hardening 0.6.1 и controlled 30B/component hardening 0.6.2 реализованы. Quality targets 0.2.2 относятся к original/held-out archetypes и не доказывают generalization на произвольных предметных областях
**Владелец компонента:** `generation_core`  
**Связанный документ:** `../PRD.md`  
**Порядок:** scientific hardening → SD language + import/export → backend → advanced analysis  
**Основание:** анализ `sdcloud_old/code`, текущего `generation_core`, sdcloud.io, публикаций ИТМО и `SDXorg/test-models` / `alexprey/test-models`

## 1. Контекст

Текущий `generation_core` уже предоставляет CLI, REST API, PostgreSQL job registry, Redis/Taskiq worker, изолированные workdir, идемпотентность, PySD/SciPy simulation и экспорт Python/Vensim. Это работающая сервисная основа, но предметный контракт пока поддерживает только скалярные ODE с `INTEG`, арифметикой и небольшим набором NumPy-функций.

Проведённый анализ выявил проблемы, которые нельзя закреплять в будущих backend и frontend:

1. Нулевые stocks и constants ошибочно заменяются ненулевыми значениями.
2. Неизвестные параметры молча получают произвольные значения без явных assumptions.
3. `integration_method` не влияет на PySD: используется Euler независимо от запрошенного метода.
4. SciPy fallback заменяет Euler/RK4 на RK45, искажает временную сетку при некратном шаге и возвращает только stocks.
5. Единицы измерения хранятся, но не проверяются.
6. CLD/SFD могут не соответствовать уравнениям; structural warnings не блокируют некорректные графы.
7. Отсутствуют lookups, delays, smooth, события, условия, subscripts, Vensim/XMILE import, XMILE/CSV export.
8. Нет научного benchmark и проверки качества реального OpenRouter; текущий fixture подтверждает только работу pipeline.

Оригинальный sdCloud.io развивался как облачная среда выполнения и обмена готовыми SD-моделями, а не как text-to-model LLM generator. Его поддерживаемый модельный диалект и исследования полезны как ориентир для simulation/import/export, но не как доказательство существования AI-генерации из текста.

## 2. Цели

1. Гарантировать, что успешный результат является исполняемой и семантически проверенной SD-моделью, а не только синтаксически валидным JSON.
2. Ввести стабильный canonical ModelDocument 2.0 до появления зависимых backend/frontend.
3. Сделать численный метод, временную сетку и engine прозрачными и соответствующими фактическим вычислениям.
4. Поддержать практический базовый диалект Vensim/XMILE, включая lookups, условия, события, delays и smooth.
5. Добавить безопасный импорт существующих моделей и воспроизводимый экспорт.
6. Улучшать LLM-генерацию через проверенные примеры и измеримые validators, а не через неограниченные self-reflection/multi-agent вызовы.
7. Сохранить CLI-first и независимость core от пользователей, бесед, JWT и продуктовой БД.
8. Заложить расширение к сценариям, внешним рядам, sensitivity analysis и calibration без повторной смены основного контракта.

## 3. Принципы

1. **Canonical IR — единственный источник истины.** Python, Vensim, XMILE, CLD, SFD и simulation формируются из него.
2. **Никаких незаметных научных исправлений.** Нули сохраняются; допущения явные; запрещено silently clamp, подставлять «правдоподобные» коэффициенты или менять topology.
3. **Запрошенное не выдаётся за фактическое.** Engine, integration method, timestep, saveper и fallback фиксируются по факту.
4. **Fallback не меняет математику.** Нельзя заменять модель, метод или stateful semantics ради успешного статуса.
5. **Валидность важнее завершения любой ценой.** При ошибке возвращается actionable error, а не `done` с искажённой моделью.
6. **Графы производные, а не самостоятельные догадки LLM.** SFD строится из topology; CLD сверяется с dependency graph и polarity выражений.
7. **PySD — эталон для поддерживаемых stateful SD primitives.** SciPy обслуживает только доказанно совместимое подмножество.
8. **Никакого пользовательского Python.** Входом являются canonical JSON, Vensim или XMILE; Python всегда генерируется доверенным кодогенератором.
9. **Сначала измерение, затем оптимизация.** GPU, ErlSD, distributed per-time-step execution и fine-tuning не входят в текущий план.

## 4. Объём и приоритеты

### 4.1 Обязательно до backend

- ModelDocument 2.0 и конвертер документов 1.0.
- Удаление nonzero/default postprocess-эвристик.
- Полная корректность scalar ODE simulation.
- Units/topology/capability validation.
- Детерминированные CLD/SFD из проверенной модели.
- Базовые функции, условия, события, lookups, delay/smooth/initial.
- Vensim/XMILE import; Python/Vensim/XMILE/CSV export.
- Научные regression tests и capability matrix.
- Resource limits, watchdog и воспроизводимые manifests.

### 4.2 После стабилизации IR, до публичного релиза

- Structured ModelBrief.
- Библиотека проверенных generation patterns.
- Structured LLM output и ограниченный repair.
- Offline benchmark и ограниченный live OpenRouter evaluation.

Backend можно начинать после завершения обязательного объёма из п. 4.1. LLM quality improvements не должны снова менять IR или HTTP-контракт.

### 4.3 Последующие additive-расширения

- Subscripts и многомерные переменные.
- Внешние временные ряды.
- Сценарии и сравнение запусков.
- Seeded sensitivity analysis / Monte Carlo.
- Calibration параметров по наблюдениям.
- Исследовательское восстановление уравнений по данным мониторинга.

### 4.4 Не входит

- ABM, DES, AnyLogic и произвольные ODE/PDE вне декларированного SD-диалекта.
- Выполнение загруженного `.py`, pickle, Jupyter notebook или стороннего native-кода.
- Excel/database/external data functions в первых версиях импорта.
- Визуальный редактор модели, пользователи, совместная работа и sharing UI — это backend/frontend scope.
- Автоматическое обучение на пользовательских правках без отдельного review и evaluation.
- Обещание поддержки всего Vensim или всего XMILE без capability-тестов.

## 5. Canonical ModelDocument 2.0

### 5.1 Основные поля

Документ должен содержать:

- `schema_version: "2.0"`;
- `id`, `name`, `description`;
- `time`: `unit`, `initial_time`, `final_time`, `time_step`, `saveper`;
- `variables`: typed stock/flow/auxiliary/constant components;
- `tables`: именованные lookup tables;
- `dimensions`: зарезервированный optional contract для будущих subscripts;
- `assumptions`: явные допущения и их источники;
- `provenance`: `text_generation | vensim_import | xmile_import | migration`, исходное имя/хэш, версии parser/generator;
- `capabilities`: требуемые language/runtime features;
- `validation`: status, errors, warnings, checked capabilities;
- `cld_data`, `sfd_data`: производные представления;
- `artifacts`: metadata производных Python/Vensim/XMILE, а не второй источник уравнений;
- `created_at`, `generator_version`.

`equations` в текущем виде перестаёт быть основным хранилищем. Текстовые уравнения можно формировать как derived view для UI/export, но нельзя хранить независимую вторую версию модели.

### 5.2 Идентификаторы и отображаемые имена

- `id` — стабильный ASCII identifier для выражений, API и generated Python.
- `label` — исходное человекочитаемое имя, включая пробелы и Unicode.
- `description` — пояснение компонента.
- При импорте сохраняется mapping `id ↔ original name`; коллизии slug разрешаются детерминированным suffix.
- Зарезервированные имена `time`, `np`, Python builtins и runtime functions запрещены как `id`.
- Переименование label не меняет semantics; изменение id требует согласованного обновления всех references.

### 5.3 Переменные

| Kind | Обязательные данные | Ограничения |
|---|---|---|
| `stock` | `initial: Expression`, units, optional bounds | Начальное значение может быть нулём; не зависит от `time`, flows или runtime auxiliaries |
| `flow` | `expression`, source/target для generated model, units | Хотя бы один endpoint — stock; source и target не совпадают |
| `auxiliary` | `expression`, units | Не может содержать неразрешённый algebraic cycle |
| `constant` | finite literal или constant-foldable expression, units | Не зависит от `time` и runtime variables |

Дополнительные правила:

- `bounds: {min, max, on_violation}` описывают допустимую область, но не вызывают автоматический clipping.
- `on_violation` — `error | warn`; default для явно импортированных hard bounds — `error`.
- Отрицательные stocks разрешены, если модель явно не запрещает их.
- Для generated model каждый flow имеет ровно один `source` и один `target`, каждый из которых является stock или cloud.
- Stock derivative вычисляется как `sum(inflows) - sum(outflows)` из topology.
- Для импортированной модели допускается `stock.derivative`, если topology отсутствует или неполна. Если заданы и derivative, и topology, нормализованные выражения должны совпадать; иначе модель отклоняется.
- Неоднозначно восстановленная topology помечается `inferred/missing`; она не выдаётся за подтверждённую.

### 5.4 Typed expression AST

Внешний и хранимый формат выражений — ограниченный JSON AST, а не Python source:

```json
{"op": "lit", "value": 0.1}
{"op": "ref", "name": "growth_rate"}
{"op": "time"}
{"op": "mul", "args": [{"op": "ref", "name": "population"}, {"op": "ref", "name": "growth_rate"}]}
{"op": "call", "name": "max", "args": [{"op": "lit", "value": 0}, {"op": "ref", "name": "demand"}]}
```

Lookup имеет отдельную форму с именем зарегистрированной таблицы:

```json
{"op": "lookup", "table": "effect_of_pressure", "arg": {"op": "ref", "name": "pressure"}}
```

Требования:

- Pydantic discriminated schemas для всех AST nodes.
- Только whitelisted operators/functions и явное число аргументов.
- Все literal values конечны; booleans допускаются только в условиях.
- Нет imports, attribute access, lambda, comprehensions, assignment, dynamic indexing или arbitrary calls.
- LLM может вернуть безопасную DSL-формулу, число, canonical JSON AST или AST-подобную строку; `pipeline/expression_parser.py` нормализует их без `eval`. Внутри и при хранении используется только typed AST.
- Начальные ограничения: expression ≤ 10000 исходных символов, ≤ 500 AST nodes, глубина ≤ 50.
- Нормализация сохраняет эквивалентность и не выполняет агрессивные символические упрощения, меняющие пограничную семантику.

### 5.5 Единицы и время

Единица представляется отображением base unit → exponent:

```json
{"person": 1, "year": -1}
```

- `{}` — dimensionless; `null` — неизвестная/не распарсенная единица.
- Исходная `units_raw` сохраняется.
- Поддерживаются `*`, `/`, parentheses и integer powers.
- Alias registry версионируется; неизвестные слова не угадываются автоматически.
- Без явного conversion registry нельзя незаметно конвертировать дни/месяцы/годы.
- `time.unit` обязателен для generated model.

Проверки:

- add/sub/min/max/comparison требуют совместимые единицы.
- mul/div комбинируют exponents.
- exp/log/trigonometry принимают dimensionless аргументы.
- sqrt требует чётные exponents; power с нецелой dimensionless степенью требует поддержки rational units, иначе warning/error по capability.
- flow units = stock units / `time.unit` для каждого подключённого stock.
- delay/smooth time constants имеют `time.unit`.
- lookup декларирует input/output units.
- Вероятности и доли должны быть dimensionless и иметь bounds `[0,1]`, если это заявлено семантикой переменной.

### 5.6 Lookup tables

Таблица содержит:

- `id`, `label`;
- упорядоченные по x пары finite `(x,y)`;
- `x_units`, `y_units`;
- `interpolation: linear` — единственный обязательный режим первой версии;
- `extrapolation: clamp | linear | error`, явно сохранённый из источника; default для generated table — `clamp`.

Дублирующиеся x и пустые таблицы запрещены. Лимит первой версии — 1000 точек на таблицу. Нелинейные interpolation modes не эмулируются linear без ошибки capability.

### 5.7 Assumptions и provenance

Каждое assumption содержит:

- `path` на переменную/свойство;
- выбранное значение или описание решения;
- `source: user | archetype | llm_inferred | imported | migration`;
- понятное `rationale`;
- `requires_confirmation: boolean`.

`GenerationRequest.assumption_policy`:

- `allow_inferred` — допущения разрешены, но все попадают в результат и warnings;
- `require_explicit` — нехватка существенного параметра даёт `MISSING_PARAMETER` с путями требуемых полей.

Не должно быть постобработки, меняющей значение без связанного assumption/provenance record.

### 5.8 Capabilities

Минимальные значения:

- `scalar_ode`, `basic_math`, `conditional`, `events`, `lookup`;
- `delay`, `smooth`, `initial`;
- `subscripts`, `external_series`;
- `vensim_import`, `xmile_import` — в provenance/capability report, а не как признак исполняемости.

Для каждой модели validator вычисляет:

- `pysd_euler: supported | unsupported`, причины;
- `scipy_fixed: supported | unsupported`, причины;
- `scipy_adaptive: supported | unsupported`, причины;
- `vensim_export`, `xmile_export`, `cld`, `sfd` support и warnings.

CLI/API могут запросить только заявленную поддерживаемую комбинацию. Неподдерживаемая возможность даёт `UNSUPPORTED_CAPABILITY`, а не частичный неправильный результат.

## 6. Поддерживаемый язык уравнений

| Группа | Первая обязательная версия | Правила |
|---|---|---|
| Арифметика | `+ - * / **`, unary +/- | Finite values; переполнение/NaN/Inf — simulation error |
| Math | `exp`, `log`, `log10`, `sqrt`, `sin`, `cos`, `tan`, `power`, `abs` | Проверка domain и units |
| Min/max | `min`, `max`, `minimum`, `maximum` | Совместимые units; aliases нормализуются |
| Comparisons | `< <= > >= == !=`, `and`, `or`, `not` | Только в condition; сравниваемые units совместимы |
| Условия | `if_then_else`, безопасный conditional AST | В PySD lazy branch semantics сохраняются |
| Safe division | `xidz`, `zidz` | Соответствие Vensim/PySD semantics |
| События | `step`, `pulse`, `pulse_train`, `ramp` | Семантика привязана к integration timestep и проверяется golden tests |
| Tables | `lookup` | Только зарегистрированная таблица |
| Delays | `delay1`, `delay3` | Stateful; PySD/Euler в первой версии |
| Smoothing | `smooth`, `smooth3` | Stateful; initial value поддерживается явно |
| Initialization | `initial` | Не вычисляется повторно на каждом шаге |
| Subscripts | Отдельный последующий этап | До реализации — явный unsupported error |

`DELAY N`, `SMOOTH N`, pipeline delay, trend, sample-if-true и random functions добавляются только вместе с отдельными golden tests. Random/deterministic stochastic functions требуют явный seed и не включаются в deterministic generation suite без него.

## 7. Валидация модели

### 7.1 Уровни

1. **Schema:** типы, лимиты, references, уникальность id.
2. **Expression:** AST whitelist, arity, domains, запрещённые dependencies.
3. **Topology:** stocks/flows/clouds, отсутствие dangling flows, derivative consistency.
4. **Units:** размерный анализ и time-unit consistency.
5. **Algebraic dependencies:** auxiliary graph должен быть DAG; stock-mediated feedback разрешён.
6. **Graph consistency:** CLD/SFD соответствуют canonical dependencies/topology.
7. **Capabilities:** выбранные engine/method/export поддерживают модель.
8. **Simulation:** convergence, finite outputs, bounds, размер результата.

### 7.2 CLD

- Nodes создаются из canonical variables.
- Information links создаются из AST dependencies, а flow→stock links — из topology.
- Polarity выводится из выражения там, где она однозначна.
- При нелинейной/переменной polarity используется `unknown` либо пометка условия; запрещено угадывать `+/-`.
- LLM может предложить пояснения и предполагаемые loops, но не менять подтверждённый graph.
- `reinforcing/balancing` вычисляется только для loops с известной polarity.
- Отсутствие feedback loop — warning/характеристика модели, не обязательная ошибка.
- Дубликаты nodes/edges и unknown references — ошибки.
- Перечисление cycles ограничено; при обрезании результата выставляется `loops_truncated=true`.

### 7.3 SFD

- Flow edges создаются только из source/target topology.
- Auxiliary/constant information links создаются из AST.
- Cloud создаётся один раз на соответствующий внешний endpoint; нельзя добавлять фиктивные вторые clouds для компенсации неправильной topology.
- Stock без flow — warning или error согласно `stock.allow_isolated`; default generated model — error.
- Flow без stock, dangling flow, stock↔stock edge типа `flow`, link, заменяющий material flow, — error.
- Неполная imported topology визуально помечается и не скрывается.

### 7.4 Диагностика

Structured issue:

```json
{
  "code": "INCOMPATIBLE_UNITS",
  "severity": "error",
  "path": "variables.births.expression",
  "message": "people and people/year cannot be added",
  "hint": "Check whether births is a flow and whether its time unit is year"
}
```

`validation.status`: `passed | passed_with_warnings | failed`. Модель со статусом `failed` не может получить job `done`. Пользователю возвращаются безопасные diagnostics без stack traces, секретов и полных prompt payloads.

## 8. Simulation 2.0

### 8.1 Параметры

```text
engine: auto | pysd | scipy = auto
integration_method: euler | rk4 | rk45 | dop853 | lsoda | bdf = euler
initial_time: finite float = model.initial_time
final_time: finite float = model.final_time
time_step: float > 0 = model.time_step
saveper: float > 0 = model.saveper
parameters: dict[constant_id, finite float] = {}
stock_initial: dict[stock_id, finite float] = {}
rtol: float > 0 = 1e-6 (adaptive only)
atol: float > 0 = 1e-9 (adaptive only)
```

Старый `custom_params` разделяется на `parameters` и `stock_initial`. Произвольная замена flow/auxiliary function на константу запрещена. Unknown ids отклоняются.

### 8.2 Выбор engine

| Модель/метод | Обязательное поведение |
|---|---|
| `auto + euler`, PySD supported | PySD primary |
| PySD failure, SciPy совместим, euler | SciPy fallback с тем же методом и `fallback_reason` |
| `rk4` | SciPy fixed-step, только compatible ODE subset |
| `rk45/dop853/lsoda/bdf` | SciPy adaptive, только compatible continuous ODE subset |
| Delay/smooth/initial/events/lookup вне доказанного SciPy subset | PySD/Euler либо `UNSUPPORTED_CAPABILITY`; не подменять метод |
| Явно выбранный engine не поддерживает модель | `UNSUPPORTED_ENGINE`, без скрытого fallback |
| Несовместимость обоих engines | Ошибка с безопасными причинами обоих |

Adaptive methods не разрешены для stateful/discontinuous моделей, пока корректность не доказана тестами. Нельзя передавать Euler-модель в SciPy RK45 и выдавать результат за fallback той же симуляции.

### 8.3 Временная сетка

- `final_time > initial_time`; отрицательный `initial_time` разрешён, если модель это допускает.
- `time_step` — integration step; `saveper` — output interval.
- `(final_time - initial_time) / time_step` и `saveper / time_step` должны быть целыми в пределах числового tolerance.
- Некратная сетка отклоняется `INVALID_TIME_GRID`; запрещено незаметно менять шаг через `linspace`.
- `initial_time` и `final_time` всегда включены; output timestamps строятся от `saveper`, а не от количества точек.
- Для adaptive solver `time_step` задаёт `max_step`; `saveper` задаёт `t_eval` и не изменяет фактический integration method.
- Максимум 10 000 output points на запуск в базовой конфигурации.

### 8.4 Результат

`SimulationResult 2.0` содержит:

- `schema_version`, `model_id`, `model_hash`;
- `time` и ряды для **каждой** scalar variable: stocks, flows, auxiliaries, constants;
- выбранные/flattened series для будущих subscripts по отдельному контракту;
- `requested_engine`, `engine`, `fallback_reason`;
- `requested_method`, `integration_method` фактический;
- `time_step`, `saveper`, `rtol/atol`, если применимо;
- solver stats, если доступны: steps, evaluations, convergence;
- warnings и unit/bounds violations;
- `created_at`, `duration_seconds`.

Все series имеют одинаковую длину. NaN, Inf, несовпадение длин и неполный набор variables являются ошибкой, а не успешным частичным результатом.

### 8.5 Численные критерии

- Для fixed-step методов проверяются известные значения и порядок сходимости.
- Для adaptive методов проверяется сходимость к analytic/reference solution в заданных tolerances.
- PySD и SciPy сравниваются только на общей поддерживаемой модели, методе, timestep и output grid.
- Для stateful/discontinuous моделей используются golden outputs соответствующего PySD/Vensim semantics, а не generic RK45 как «эталон».

## 9. Import и export

### 9.1 Поддерживаемые форматы

| Формат | Import | Export | Комментарий |
|---|---|---|---|
| Canonical JSON 1.0 | Через migrator | Нет, кроме derived compatibility view при необходимости | Не исполнять сохранённый `python_code` |
| Canonical JSON 2.0 | Да | Да | Основной контракт |
| Vensim `.mdl` | Да, declared subset | Да | Сохранять labels, units, control vars |
| XMILE `.xmile` | Да, declared subset | Да | Безопасный XML, без внешних entities |
| Python `.py` | **Нет** | Да | Только trusted deterministic codegen |
| Simulation JSON | Нет как model | Да | Полные series + metadata |
| CSV | Нет в базовом import | Да | `time` + все scalar variable ids |

### 9.2 Import pipeline

`read → size/format checks → safe parse → normalize to IR → schema/AST/topology validation → capability report → exports`

- PySD parsers можно использовать как translation layer, но загруженный/translated Python не исполняется до проверки доверенного generated AST.
- DTD, external entities, network/file references и external data imports запрещены.
- Лимит исходного файла по умолчанию — 5 MiB; archive uploads не принимаются.
- Macros разворачиваются только bounded parser'ом; arbitrary code/include не поддерживаются.
- Неподдерживаемые функции собираются в capability errors с именами и путями, а не заменяются нулём/NaN.
- Неизвестная topology или units сохраняются как unknown/inferred с warning; они не выдаются за подтверждённые.
- Source hash, parser version, unsupported features и warnings попадают в manifest.

### 9.3 Export и round-trip

- Python генерируется только из IR после validation.
- Vensim/XMILE содержат model control parameters и все поддерживаемые components.
- Round-trip проверяется по semantics и numerical outputs, а не побайтовому совпадению текста.
- `IR → Vensim → IR` и `IR → XMILE → IR` не должны терять variables, topology, units, lookup points и initial values.
- CSV имеет header `time,<variable_id...>` и ту же временную сетку, что JSON.

### 9.4 CLI

```bash
uv run python generate.py --input request.json --workdir work/<id> --output out/model.json
uv run python simulate.py --model model.json --params params.json --workdir work/<id> --output out/simulation.json
uv run python convert.py import --input model.mdl --workdir work/<id> --output out/model.json
uv run python convert.py export --model model.json --format xmile --output out/model.xmile
uv run python convert.py export --model model.json --format vensim --output out/model.mdl
uv run python convert.py export --model model.json --format python --output out/model.py
```

Симуляционный CSV выгружается `simulate.py --csv out/simulation.csv` либо как стандартный artifact рядом с JSON. Все команды имеют ненулевой exit code при ошибке и не создают misleading final manifest `done`.

### 9.5 REST

Сохраняются существующие jobs API. Добавляется:

- `POST /api/v1/models/import` — upload Vensim/XMILE, `202 Accepted`, `Job(kind=import)`;
- generation job формирует `model.json`, `model.py`, `model.mdl`, `model.xmile` для поддерживаемого subset;
- simulation job формирует `simulation.json`, `simulation.csv`;
- `GET /jobs/{id}/files/{filename}` допускает только whitelist новых артефактов;
- результаты generation/import/simulation имеют schema 2.0;
- старые model 1.0 принимаются simulation endpoint через migrator.

Idempotency import включает hash содержимого файла и options. Повтор того же ключа с другим файлом — conflict.

## 10. LLM generation 2.0

### 10.1 Pipeline

`brief → structure/topology → expressions → normalize → validation → graphs → exports`

1. **ModelBrief:** цель, границы, aggregation, горизонт, time unit, stocks, flows, exogenous inputs, ожидаемые loops и assumptions.
2. **Structure:** переменные, kinds, units, source/target flows, initial/constants.
3. **Expressions:** typed AST, а не Python.
4. **Normalize:** derivative из topology, canonical names, alias normalization без смены значений.
5. **Validation:** все уровни из раздела 7.
6. **Graphs:** детерминированные CLD/SFD.
7. **Exports:** trusted code generators.

`cld_data` и `sfd_data` больше не являются независимыми LLM outputs.

### 10.2 Structured output и repair

- Strict JSON Schema применяется на brief, variables, equations, chat и repair; Pydantic validation обязателен независимо от provider.
- Stock и constant получают ненулевой `initial` на structure-стадии. Значение constant сохраняется на equations-стадии; самоссылка не заменяет параметр. Если flow endpoints указывают на stock, kind нормализуется, но отсутствующее initial не выдумывается движком.
- Prompt использует числовые initial либо DSL; голое `lit` не считается значением и отклоняется как unknown reference.
- Unstructured fallback не выполняется молча: доступен только через явный `*_ALLOW_UNSTRUCTURED_FALLBACK=1`.
- Repair получает текущий fragment и structured errors. Общий bounded budget по умолчанию — 3 попытки на run и покрывает malformed JSON, ранние schema/reference errors и semantic repairs.
- Unknown references в stock initial и expression IDs проверяются на variables/equations стадиях до полной сборки документа; equations для stocks игнорируются, так как derivative определяется topology.
- Для Bass diffusion semantic validation требует зависимость adoption от потенциальных пользователей, а word-of-mouth — от обеих групп. Units-only прохождение не признаётся достаточным доказательством корректной модели.
- Нет автоматического paid retry после окончательной semantic failure.
- Repair не может молча удалить ошибочный stock/flow, изменить units ради прохождения или заменить неизвестную функцию нулём. Пропущенные в ответе variables сохраняются. При units-only ошибках kinds и topology сохраняются; при topology/semantic ошибках kind и endpoints можно исправить, включая восстановление constant, ошибочно принятого за stock.
- После repair обязательны полная повторная validation и smoke-симуляция готовой модели; repair-ответы сохраняются в workdir.

### 10.3 Pattern library

Встроенная versioned библиотека из 16 archetypes в core, не в продуктовой БД:

- exponential and logistic growth;
- teacup cooling;
- SIR и seasonal SIRS;
- predator–prey с явной conversion efficiency;
- Bass diffusion;
- inventory и backlog;
- workforce/aging chain;
- supply chain delay и supply chain bullwhip;
- renewable resource;
- student club с capacity, burnout и campaigns;
- Lorenz, Van der Pol и Duffing.

Каждый pattern содержит description, tags, canonical IR, units, topology, assumptions, expected qualitative behavior и numerical fixture. Подбор первой версии — deterministic по tags/keywords; embeddings добавляются только при измеримом выигрыше. В prompt передаётся не сырой AST, а соответствующее structure schema представление: `initial` у stock/constant, числа и короткие DSL-формулы, topology flows без equations. Это представление не меняет canonical модель и покрыто offline contract test.

Нельзя копировать текущий fixture `predation` как приток predators без conversion efficiency в библиотеку «правильных» примеров.

### 10.4 Оценка качества

- Offline fixtures не выполняют сеть и полностью воспроизводимы.
- Отдельный benchmark: 26 описаний, 3 запуска на описание с фиксированными provider settings, симуляция полного горизонта.
- Behavior-oracles для repeated waves, bullwhip, campaign wave, chaotic sign changes, limit cycle и two-well switching дополняют finite/dynamic checks.
- Метрики: executable rate, semantic pass, units pass, topology pass, graph consistency, assumptions visibility, repair rate, latency, tokens/cost.
- Semantic pass оценивается по essential stocks/flows/topology/units и ожидаемому поведению, а не совпадению имён с единственным эталоном.
- Начальные release targets: executable ≥ 90%, semantic ≥ 85%, explicit assumptions = 100%, graph consistency = 100% среди принятых моделей. Это цели новой оценки, не утверждение о текущем качестве.
- Live OpenRouter smoke обязателен перед release, но не входит в обычный offline test suite. API keys и raw prompts не попадают в логи.

### 10.5 Зафиксированные контракты последующих расширений

Эти возможности не блокируют backend, но реализуются в уже описанном IR, а не через параллельные форматы.

**Subscripts:**

- `dimensions` содержит именованные наборы string element ids; переменная декларирует `subscripts` как ссылки на dimensions.
- Scalar и array operations используют согласованные coordinates; запрещено неявное positional broadcasting несовместимых dimensions.
- Aggregation (`sum`, `prod`, `vmin`, `vmax`) явно перечисляет сокращаемые dimensions.
- Результат может быть canonical nested series либо deterministic flattened columns `variable[element,...]`; выбор задаётся параметром `flatten_output`.
- Subranges, subscript mapping и агрегации по выбранным элементам включаются только со своими golden tests.

**External series и сценарии:**

- `input_series` содержит sorted unique finite timestamps и finite values для разрешённых exogenous constants.
- Первая версия использует linear interpolation; поведение вне диапазона — `clamp | error`, по умолчанию `error`.
- Series нельзя использовать для подмены stock, flow или вычисляемого auxiliary.
- `Scenario` — named immutable набор constant overrides, stock initial overrides и input series поверх одного `model_hash`.
- Batch scenario job сохраняет каждый запуск отдельно и возвращает comparison manifest с общими variables/time grid; лимит по умолчанию — 50 сценариев.
- REST добавляет `POST /api/v1/scenario-runs`; CLI — `scenarios.py --model ... --scenarios ...`; это новый job kind, не скрытая группа независимых задач без общего статуса.

**Sensitivity / Monte Carlo:**

- Конфигурация содержит explicit seed, число runs, distributions и sampling targets.
- Первые distributions: `uniform`, `normal`, `lognormal`, `discrete`; параметры и bounds обязательны.
- Каждый sample сохраняется вместе с seed/config hash, чтобы запуск был воспроизводим.
- Summary содержит mean, std и заданные quantiles по времени/variables; сырые runs могут быть отдельными файлами с лимитами размера.
- Некорректный run не исчезает из статистики незаметно: failures имеют count, reasons и явную политику `fail_fast | keep_partial`.

**Calibration:**

- Вход — canonical model, CSV/JSON observations, соответствие observed columns переменным и bounded fit parameters.
- Первая цель — weighted least squares; явно задаются weights, initial values и method settings.
- Результат содержит fitted values, residual time series, RMSE/MAE, convergence и reproducible simulation config.
- Калибровка не изменяет исходную модель: создаётся новый model revision с provenance и отдельным hash.
- Восстановление topology/flow equations по наблюдениям является отдельным исследовательским режимом и не выдаётся за parameter calibration.

## 11. Миграция ModelDocument 1.0

1. Прочитать variables/equations, сохранить description, created_at и исходные labels.
2. Разобрать `integ(net_flow, initial)` в stock initial/derivative.
3. Преобразовать безопасный RHS в typed AST; `python_code` игнорировать и создать заново.
4. Сохранить нули без старого postprocess.
5. Восстановить flow endpoints по знакам references в stock derivative; пометить их `migration/inferred`.
6. При неоднозначной topology сохранить derivative и выдать warning; не угадывать SFD.
7. Разобрать известные units через alias registry; неизвестные сохранить как `null + units_raw`.
8. Провести validation и выдать найденные старые scientific issues как warnings/errors, не исправляя их молча.
9. Результат всегда сериализовать как 2.0; версию generator/migrator записать в provenance.

Текущий predator–prey fixture сохраняется как characterization input, но эталонный fixture должен быть исправлен явно: predator births отделяются от prey predation и связаны conversion efficiency.

## 12. Надёжность и безопасность сервиса

- `SERV_WORKER_CONCURRENCY` реально управляет semaphore; сейчас значение захардкожено и должно быть исправлено.
- Generation/simulation/import имеют отдельные configurable timeouts.
- Subprocess получает CPU, address-space/memory, output-size и file-count limits; превышение даёт sanitised resource error.
- Контейнер worker запускается non-root, с drop capabilities, no-new-privileges, read-only FS кроме workdir, CPU/memory/PIDs limits на уровне Compose.
- При timeout завершается вся process group, без оставшихся дочерних процессов.
- Каждый job имеет isolated workdir, atomic artifacts и bounded logs/results.
- Watchdog отмечает stale pending/running jobs как error с `STALE_JOB`; автоматически не повторяет потенциально платную генерацию.
- Retry создаёт новый attempt, сохраняет предыдущие logs и не нарушает idempotency history.
- Model variables, time series, AST size, table size и output points имеют лимиты до начала дорогих вычислений.
- Внутренние пути, секреты, raw provider response и stack traces не попадают в публичную ошибку.

## 13. Артефакты и наблюдаемость

Manifest содержит:

- schema/generator/parser versions;
- model/source hashes;
- stages и durations;
- LLM provider/model, attempts, usage/cost при наличии, без prompts/keys;
- assumptions/warnings/capabilities summary;
- requested/actual engine/method/time grid;
- output files, sizes и checksums;
- validation status и безопасный error summary.

Structured logs содержат `job_id`, `attempt`, `stage`, `duration`, `engine`, `method`, `fallback`, `validation_status`. По job ID должна быть видна причина выбора fallback и фактический численный метод.

## 14. Тестовая стратегия

### 14.1 Baseline и characterization

До изменений зафиксировать текущие defects как regression cases:

- zero stock превращается в 100 — после исправления должен остаться нулём;
- PySD Euler при запросе RK45 — после исправления метод должен совпадать с фактическим;
- SciPy RK4≠RK45;
- `time_step=0.3` на `[0,1]` — явный grid error, не другая сетка;
- fallback обязан вернуть flows/auxiliaries/constants;
- CLD/SFD invalid cases не должны получать `valid=true` из-за отфильтрованных warnings.

### 14.2 Scientific golden suite

| Модель | Проверка |
|---|---|
| Exponential growth | Analytic solution; Euler/RK4/adaptive; все series |
| Logistic growth | Analytic solution и carrying capacity |
| Teacup | Analytic cooling; units |
| SIR | Нулевой Recovered; сохранение S+I+R |
| Predator–prey | Conversion efficiency; qualitative cycles; units |
| Inventory/backlog | Nonnegative policy/bounds; topology |
| Workforce | Lookup, MIN, hiring/maturation/departure |
| Rössler | Coupled ODE и reference trajectory |
| Delay/smooth | Golden output PySD/Vensim semantics |
| Events/lookups | Boundary times, interpolation/extrapolation |

Дополнительно: auxiliary cycle, incompatible units, flow without stock, derivative/topology mismatch, unknown lookup, zero denominators, NaN/Inf, unsupported functions, excessive AST/grid/file size.

### 14.3 Contract и integration tests

- CLI generate/simulate/import/export без backend.
- REST 202 → polling → result/files для всех job kinds.
- Model 1.0 migration и 2.0 round-trip.
- Vensim/XMILE import → simulation → export → reimport с численным сравнением.
- Идемпотентность, retry, stale watchdog, timeout/resource limit, worker restart, две параллельные задачи.
- Невозможность исполнить malicious equation, uploaded Python, XML external entity и path traversal.
- Для forced fallback requested/actual method совпадают.
- Ни один success test не проверяет только initial values/finite numbers: обязательны numerical/semantic assertions.

### 14.4 Стандартные проверки

```bash
uv run pytest
uv run ruff check .
```

Дополнительно перед release: Docker E2E для generate/import/simulate, реальный OpenRouter benchmark с ограниченным бюджетом и numerical capability report.

## 15. Этапы и Definition of Done

### Этап 0. Baseline

- Зафиксировать defects regression tests и текущий behavior report.
- Сформировать scientific corpus и источники golden outputs.
- Выпустить JSON Schema черновик IR 2.0/capability matrix.

**DoD:** defects воспроизводятся тестами; corpus имеет проверяемые эталоны; не приняты непроверенные golden values.

### Этап 1. Scientific hardening

- IR 2.0/migration, explicit assumptions, удаление эвристик.
- Units/topology/AST/DAG validation.
- Исправление engine/method/grid/all-series.
- Детерминированные CLD/SFD.
- Resource limits/watchdog.

**DoD:** scientific unit tests и CLI regression зелёные; zero SIR корректен; методы и сетка соответствуют metadata; все variables возвращаются; некорректные topology/units не проходят как `done`.

### Этап 2. SD language и interoperability

- Conditional/events/lookups/delay/smooth/initial.
- Vensim/XMILE import/export и CSV.
- Capability-aware engine routing.
- Docker/API integration новых job kinds.

**DoD:** golden suite для новых функций зелёный; round-trips не теряют semantics; unsupported features явно отклоняются; REST/CLI выдают эквивалентные результаты.

**Backend gate:** после этапов 0–2 IR, simulation и artifacts стабильны; backend может использовать их без последующей ломающей миграции ради базовых возможностей.

### Этап 3. LLM quality

- ModelBrief, patterns, structured output, bounded repair.
- Offline benchmark и live OpenRouter evaluation.

**DoD:** опубликованы измеренные metrics; достигнуты п. 10.4 targets либо release сознательно не допускается; нет скрытых assumptions и graph inconsistencies.

### Этап 4. Advanced analysis

- Subscripts, external series, scenarios, seeded sensitivity, calibration.
- Каждая возможность включается отдельно через capabilities, без изменения базового IR semantics.

**DoD каждой возможности:** отдельные numerical tests, resource limits, CLI/REST contracts и regression suite.

## 16. Сквозная приёмка

1. SIR с нулевым Recovered сохраняет население и не получает искусственных 100.
2. Неизвестный коэффициент либо требует ввода, либо явно виден как assumption.
3. Euler, RK4 и adaptive methods выполняются именно указанным способом; metadata не врёт.
4. При одинаковых условиях PySD/SciPy на общем subset согласуются в допусках.
5. Все variable series доступны после любого successful simulation.
6. Некратная сетка, неправильные units, dangling flow и auxiliary cycle дают понятную ошибку.
7. Lookup/event/delay/smooth проходят golden tests; unsupported capability не эмулируется неправильно.
8. Vensim и XMILE можно импортировать, запустить и экспортировать без пользовательского Python.
9. CLD/SFD соответствуют AST/topology; отсутствие loop само по себе не портит модель.
10. CLI и REST проходят одинаковые scientific cases; все стандартные lint/test/Docker проверки зелёные.
11. Worker timeout/restart не оставляет бесконечный running job и не создаёт скрытый duplicate paid generation.
12. Live OpenRouter quality задокументирован отдельно от offline fixture success.

## 17. Риски

| Риск | Решение |
|---|---|
| PySD и SciPy расходятся в stateful semantics | Ограничить SciPy compatible subset; capability errors вместо fallback |
| Полный Vensim/XMILE слишком велик | Declared subset, capability matrix, corpus-driven расширение |
| IR станет избыточным/противоречивым | Единый AST, derivative/topology consistency, derived artifacts only |
| Размерный анализ блокирует старые модели | Unknown units с warning; strict mode для generated models |
| Delay/events чувствительны к timestep | Fixed semantics и boundary golden tests |
| LLM repair увеличивает стоимость | Жёсткие attempt/token budgets, нет blind retries |
| Миграция сохранит старые scientific errors | Provenance + warnings/errors, никаких скрытых исправлений |
| Большие модели исчерпывают память | Предварительные limits, process isolation, streaming/chunking в advanced этапе |

## 18. Источники

- Текущие contracts/pipeline: `pipeline/schemas.py`, `pipeline/generation.py`, `pipeline/expressions.py`.
- Graphs/codegen: `pipeline/graphs.py`, `pipeline/codegen.py`.
- Simulation: `pipeline/simulation/engine.py`, `pipeline/simulation/scipy_runner.py`.
- Legacy behavior: `../sdcloud_old/code/backend/app/utils/model_postprocess.py`, `services/generation`, `services/simulation`.
- [Оригинальный sdCloud](https://sdcloud.io/).
- [История проекта у Veesp](https://veesp.com/blog/sdcloud/).
- [sdCloud: Cloud-based computation environment, 2016](https://proceedings.systemdynamics.org/2016/proceed/papers/P1164.pdf).
- [Cloud execution architecture, 2018](https://ceur-ws.org/Vol-2344/paper4.pdf).
- [Adaptation of SD execution algorithms, 2018](https://www.fruct.org/files/publications/volume-22/fruct22/Mul.pdf).
- [Automated Modelization of Dynamic Systems, 2018](https://www.fruct.org/files/publications/volume-23/acm23/Per.pdf).
- [Original-project test-model corpus](https://github.com/alexprey/test-models).

## 19. Состояние реализации (baseline 0.2.0)

- Реализованы этапы 0–4 и hardening 0.2.0: ModelDocument 2.0, scientific hardening, SD language, Vensim/XMILE interoperability, ModelBrief, 16 validated patterns, DSL normalization, strict output, ранний bounded repair, subscripts, external series, scenarios, sensitivity analysis и calibration.
- Offline suite: 96 passed; Ruff: All checks passed.
- Docker E2E подтверждён для generation/simulation/import, scenarios, sensitivity, calibration, subscripts и external series.
- Live OpenRouter baseline predator–prey на финальном коде: 0 repairs, 10 variables, 41 simulation point, все значения конечные. Live SIRS с остаточным `R₀ < 1` после bounded repairs был отклонён semantic validation; это не засчитывается как успешная генерация.
- Полный benchmark 26 описаний × 3 запуска не выполнялся; runner и corpus доступны в `benchmark.py` и `pipeline/benchmark_prompts.json`.
- Subscripts поддерживаются в canonical IR и PySD/Vensim, включая 1D/2D arrays, indexed references и aggregation. SciPy для subscripts отклоняется capability error.
- Subscripted XMILE export и subscripted import не заявлены как поддерживаемые и возвращают явный unsupported error; базовые scalar Vensim/XMILE round-trips работают.
- Backend и frontend реализованы; границы модулей сохранены.

## 20. Локальный inference 0.2.0

- `pipeline/llm.py` поддерживает `openrouter`, `fixture` и `local`/`vllm`/`openai_compatible` через OpenAI-compatible `/chat/completions`.
- Local provider требует `LOCAL_LLM_MODEL`, использует `LOCAL_LLM_BASE_URL` и не требует API key. Таймаут, max tokens, structured output и явный unstructured fallback настраиваются через `LOCAL_LLM_*`.
- `docker-compose.local-llm.yml` добавляет vLLM и направляет gen-api/gen-worker только на него. По умолчанию используется `QuantTrio/Qwen3-VL-30B-A3B-Instruct-AWQ`, max model len 16384 и GPU memory utilization 0.92.
- Целевое окружение — NVIDIA GPU с 24 GB VRAM и NVIDIA Container Toolkit. Для другого OpenAI-compatible сервера отдельный vLLM container не обязателен.
- Первая загрузка весов требует сети или подготовленного Hugging Face cache; после загрузки внешние LLM API не используются и облачный fallback отсутствует.
- На RTX 5090 Laptop 24 GB под WSL2 подтверждены `/v1/models`, CLI generate/simulate, REST generation/simulation и полный продуктовый сценарий. Полный benchmark 26×3 завершён; метрики и недостигнутые targets зафиксированы ниже.

## 21. Live hardening 0.2.1

- Final repair продолжается после malformed response в пределах общего budget; `null` не стирает прежние equations, failed cases сохраняют repair count. Kind-specific strict schema требует ненулевой stock initial.
- Generation-нормализация без `eval` и без изменения численной семантики: явные units нулевых literals, numeric folding, `dimensionless → {}`, удаление derivative при flow topology и `constant → auxiliary` при динамике. Импортированные модели не затрагиваются.
- Smoke выполняется на полном горизонте и входит в repair loop. Валидаторы units/topology не ослаблены ради benchmark pass-rate.
- CLI predator-prey: 22,6 с, 0 repairs, 10 variables, 41 finite point. REST teacup: 14,1 с, 0 repairs, 21 finite point. Продуктовый чат создал две версии, ответил на вопрос, запустил simulation и Python export.
- Pattern selection покрыт classification golden suite: все 26 описаний выбирают ожидаемый archetype. Полный local benchmark 26×3: 78 cases, executable 83,3%, semantic 83,3%, behavior 75,6%, average 31,256 с. Все 26 описаний имеют хотя бы один semantic success; 14 имеют behavior success во всех трёх запусках. Bullwhip 3/3, student club 2/3.
- Quality targets 90/85/85% не достигнуты. Остаточные классы: malformed JSON/DSL, unknown references и units, статические supply-delay модели, превышение 16K context в одном repair. Validators не ослаблялись. Offline suite: 104 tests; Ruff зелёный.

## 22. Протокол независимой проверки

- `pipeline/benchmark_holdout_prompts.json` содержит 16 описаний, по одному на каждый archetype, включая все behavior-oracles. После анализа live-ошибок этот набор является validation-corpus, а не неприкосновенным final holdout.
- `pipeline/benchmark_confirmation_prompts.json` содержит 16 дополнительных описаний для confirmation после завершения итераций генерации. До live-прогона этого набора нельзя заявлять его metrics; classifier проверяется отдельным offline-тестом на всех corpus.
- Основной, validation и confirmation benchmarks запускаются раздельно через `--prompts-file`. Каждый имеет независимые metrics, provider/model/structured-output metadata, max repairs, concurrency, SHA-256 corpus и pipeline source, а также output JSON; их нельзя смешивать с development baseline. Точный prompt сохраняется в каждом case. Concurrency по умолчанию 1, ограничивается semaphore и не меняет порядок результатов; для локальной GPU не повышается без отдельной проверки.
- `--artifacts-dir` сохраняет model, simulation, error и repair stages каждого case, включая успешные raw LLM responses до parsing. Перед повторным случаем прежние JSON-стадии этого case очищаются, чтобы не смешивать разные ревизии.
- Изменения направлены на structured generation, AST normalization, repair и scientific capabilities. Units/topology/semantic validators и behavior-oracles не ослабляются для повышения pass-rate.

## 23. Validation hardening после 0.2.1

- Предыдущий local 26×3 (`out/benchmark-local-26x3-v4.json`): executable/semantic/behavior 92,3%; это не свежий GPU-прогон текущего кода.
- Первый OpenRouter validation 16×3 (`qwen/qwen3-30b-a3b-instruct-2507`): 72,9%/72,9%/66,7%. Разобраны transport errors, несогласованные units, undeclared id, неверные assumptions paths и численная нестабильность.
- Network retries ограничены и отделены от semantic repair. Pattern передаёт compact DSL equations на generation/repair-стадиях; assumptions paths нормализуются только при однозначном соответствии явно заданным значениям.
- Targeted validation семи ранее проблемных archetypes: 7/7 executable, semantic и behavior. Все 18 эталонных behavior-oracles на трёх corpus также пройдены.
- Каждый завершённый benchmark-case сохраняет `case.json`; отчёт продолжает содержать corpus/pipeline hashes и provider settings. Для длительных прогонов `out/` можно подключить как `/app/work_api`, чтобы сохранять артефакты на host.
- Полный validation v9: executable 83,3%, semantic 83,3%, behavior 79,2%; targets не достигнуты. Исправлены monetary budget в Bass, equilibrium defaults, supply/bullwhip repair, `Time` и `IF THEN ELSE(...)`. Targeted v10: 5/5 по всем метрикам.
- Добавлена ранняя проверка undeclared stock endpoints; targeted savings v12 — 1/1 без repairs. ModelBrief проверяется на незапрошенные monetary inputs: targeted Bass/inventory v13 — 2/2, Bass исправлен двумя ранними repairs.
- Полный v11: 85,4% executable, 85,4% semantic, 83,3% behavior; confirmation v12 — 81,25% по всем метрикам. Targets не достигнуты. Добавлены anti-loop instructions и truncation diagnostics; targeted SIR v14 — 1/1 без repairs.
- Для новых нормированных Lorenz/VDP/Duffing equations берутся из validated pattern, с archetype-provenance и сохранением initial/constants. Explicit physical models и редактирование используют LLM path. Targeted oscillators v16 — 3/3.
- Исходный OpenRouter 26×3: 94,87% executable/semantic/behavior. Confirmation v16: 95,83% executable, 95,83% semantic, 93,75% behavior. Validation v13: 100% по всем метрикам. Targets превышены на всех трёх corpus; targeted Lorenz после brief-subset исправления — 1/1 без repairs.
- Локальная 30B (`QuantTrio/Qwen3-VL-30B-A3B-Instruct-AWQ`, RTX 5090, concurrency=1): исходный 26×3 — 98,7% по всем метрикам; held-out 16×3 — 97,9% executable/semantic и 95,8% behavior. Pipeline hash — `fd76128a730941bac144ddb0d0fb987ae710bf7a93c4fa63ebdcd59ae3637017`.
- Стандартные проверки: 143 core tests, 20 backend tests, 12 frontend tests, 2/2 browser E2E; lint, typecheck, lock и frontend build зелёные. Local quality gate пройден; production deployment не выполнялся.

## 24. Typed component hardening и независимая проверка (0.3.0)

- Добавлен independent corpus `pipeline/benchmark_independent_prompts.json`: 14 предметных областей вне 16 archetypes. Исправлены ошибки самих oracles: очередь с arrival=2 и service_time=0.125 имеет равновесие 0.25, а не 1; после конечного router burst проверяется очистка очереди, а не нулевой backlog во время поступления пакетов; delay3i является распределённой задержкой, а не жёстким переносом сигнала.
- Первый полный typed-builder benchmark `out/benchmark-openrouter-independent-14x3-v5.json`: 38,1% executable/semantic и 31,0% behavior. Он выявил неполный component JSON, placeholder units, конфликтующие каскады и неправильные ODE parameters. Ранние v2–v4 baseline были 76,19/64,29/54,76% executable и 45,24/50,0/42,86% behavior соответственно; разброс LLM не позволяет объяснять его только кодом.
- Для новых моделей вне pattern library pipeline разделён на короткий ModelBrief и отдельный ComponentPlan. Component stage использует JSON-only decoding из-за подтверждённых нулевых numeric fields при guided decoding на выбранной 30B; Pydantic, dimensional/topology validation и bounded repair остаются обязательными. Остальные stages сохраняют strict JSON Schema, глобальный unstructured fallback не включается.
- `pipeline/components.py` реализует `first_order`, `conditional_inflow`, `queue`, `scheduled_flow`, `delay` и `polynomial_ode`. Известные archetypes и редактирование base model не переключаются на builder. Свободные variables/equations stages пропускаются только при непустом valid component plan; пустой plan сохраняет старый pipeline.
- Повторный stock каскада объединяется только при совпадении initial, units, derivative и bounds; конфликты отклоняются. Cloud не требует фиктивные units. Взаимные coefficient/time_constant нормализуются, descriptive id может стать flow id, а однозначные parameter/assumption forms проходят typed normalization без угадывания формул.
- Units коэффициентов ODE вычисляются как stock/time − expression units. Пустой placeholder units для coefficient выводится, явные несовместимые units отклоняются. Неиспользуемые ODE parameters запрещены. Добавлены SI и compound unit normalization (`meter_per_second`, `per_second_squared` и т.п.) с сохранением исходного units_raw там, где оно поддерживается схемой.
- Для typed settings сохраняется TIME STEP; при превышении output limit увеличивается только кратный SAVEPER. Unquoted arithmetic вроде `1/3` и `0.08 * 0.8` после JSON parse failure нормализуется через существующий безопасный DSL без `eval`; код, нечисловые operands и нечисловой результат отклоняются.
- Targeted OpenRouter на десяти ранее проблемных описаниях (`out/benchmark-openrouter-independent-v6-targeted.json`): 10/10 executable/semantic, 8/10 behavior, repair rate 10%. Tank затем прошёл после добавления alias `lower_tank`. FitzHugh выявил потерянные numeric multipliers и malformed numeric JSON; добавлены unused-parameter validation и numeric normalizer, но targeted success не экстраполируется на полный corpus.
- Полный regression: 200 core tests, 20 backend tests, 12 frontend tests и 2/2 browser E2E; Ruff, lock, Biome, TypeScript и production frontend build зелёные. GPU в этом этапе не использовался, live-запросы выполнялись только через OpenRouter `qwen/qwen3-30b-a3b-instruct-2507`.
- Продуктовый E2E выявил отказ OpenRouter на brief schema: после удаления `components/time/assumptions` в payload оставались неиспользуемые `$defs` component-моделей. Их удаление из brief response schema подтверждено регрессионным тестом и полным OTP → chat → model → simulation → export сценарием. Отдельная ceramics-модель вне archetypes прошла typed `first_order` path, сохранила ComponentPlan, отобразила LaTeX и выполнила симуляцию без browser errors.
- Добавлен `external_benchmark.py` и `pipeline/external_benchmark.py` для независимой проверки import → simulation → numeric comparison без LLM. Источник — [SDXorg/test-models](https://github.com/SDXorg/test-models), commit `21aab02739dc5187bc9564e4d3de14e575905d2f`. Runner не входит в проект как vendored dataset; исходный corpus находится в ignored `out/`.
- Исправлены Vensim blank units/comments и декоративный `.Control` header, ранее создававшие лишние variables и неверные labels. Reference parser допускает пустые необязательные ячейки, сохраняет исходный SAVEPER и проверяет каждую stock-точку (`rtol=0.001`, `atol=1e-5`). Stock без числовых reference-точек не может быть замаскирован успешными сравнениями других stocks.
- SDXorg Vensim baseline `out/sdx-vensim-v5.json`: 154 файла, 148 с эталоном, 16 импортированы, 16 симулированы, 15 совпали численно. Остальные преимущественно требуют subscripts/macros/других неподдерживаемых importer-конструкций; это не LLM metric и не доказательство ошибки solver. Rössler имеет 120 расхождений из 9603 stock-точек (max abs 0,0093342631572213) при Euler reference и остаётся открытым numerical compatibility case.
- SDXorg — corpus моделей и canonical outputs, а не готовый text-to-model training dataset. RAG, LoRA и fine-tuning не начинались; сначала требуется отдельный согласованный corpus описаний и baseline.
- Полный independent v6 (`out/benchmark-openrouter-independent-14x3-v6.json`, pipeline `de4fa49141eb3be5bb2725d8c0713031facb5709909f17cd5448c19d1137e1cd`): 38/42, то есть 90,476% executable/semantic/behavior; graph consistency среди принятых 100%, repair rate 26,19%, average duration 8,811 с. Targets 90/85/85% достигнуты на этом development-independent corpus. FitzHugh остался 0/3 из-за coefficient/expression semantics, transport 2/3; эти ограничения запрещают объявлять универсальную стабильность.
- После v6 добавлены dimensional-literal normalization для additive ODE terms и узкий delay/first_order adapter. Их local tests проходят; targeted transport затем прошёл без repairs. Отдельный `benchmark_independent_confirmation_prompts.json` содержит 10 новых описаний вне pattern library; его live-результаты фиксируются отдельно без подстройки generator по новым IDs.
- Первый confirmation (`out/benchmark-openrouter-independent-confirmation-10x3.json`): 83,33% executable/semantic и 80% behavior; повтор v2: 83,33% по всем трём метрикам. Targets на новых описаниях не достигнуты. Это подтверждает, что development-independent 90,48% не является универсальной гарантией. Основные остаточные классы — coefficient-role errors в nonlinear recovery и массив вместо ModelBrief. Duplicate delay consumption и unique stock-name resolution исправлены без ослабления ODE validators; brief-specific repair и консервативное plural resolution добавлены для последующей проверки.
- Финальный confirmation v3 (`out/benchmark-openrouter-independent-confirmation-10x3-v3.json`, pipeline `6b00fa72dcdb7e0314d5ee2b9811098b81b4d9b13311180e9ea443b9116f0ac5`): 96,67% executable/semantic (29/30), 90% behavior (27/30), repair rate 16,67%, average duration 7,751 с. Targets 90/85/85% достигнуты и на новом corpus. Nonlinear recovery: 2/3 executable и 1/3 behavior — один coefficient-role failure и один результат без ожидаемых sign changes. Two-stage heating: 3/3 executable и 2/3 behavior из-за unresolved variable name. Эти остаточные случаи остаются ограничениями, а не скрытыми успехами.

## 25. Explicit ODE semantics и acceptance iterations (0.5.0)

- Targeted prompt/repair hardening устранил прежние ошибки coefficient roles и numeric delay fields: FitzHugh 3/3, nonlinear recovery + two-stage heating 6/6, transport 3/3. Behavior-oracle разрешает ожидаемое имя как отдельный token внутри составного stock ID только при единственном совпадении.
- Первый новый blind acceptance 12×3 (`out/benchmark-openrouter-blind-acceptance-12x3-v1.json`): 100% executable/semantic и 94,44% behavior. Два failure в forced recovery показали потерю outer multiplier при раскрытии факторизованной формулы; этот corpus больше не считается независимым после анализа.
- Numerical equivalence probe (`pipeline/ode_equivalence.py`) безопасно сравнивал explicit RHS и derivative на четырёх наборах значений через AST evaluator без `eval`. Это не символьное доказательство: неподдерживаемые или неоднозначные выражения пропускаются. Без deterministic переписывания probe отклонял неверные модели, но не всегда позволял LLM исправить их за bounded budget.
- Acceptance2 8×3 v1 (`out/benchmark-openrouter-acceptance2-8x3-v1.json`): 83,33% executable/semantic/behavior — targets не достигнуты, recovery_loop 0/3. Поэтому добавлен deterministic explicit RHS builder: только верхнеуровневые add/sub разбиваются на terms; outer numeric/parameter coefficient выносится без раскрытия скобок; `/3` сохраняется как `1/3`; decorative parameters удаляются, а используемые named parameters сохраняются. Он применяется только при high-confidence `dX/dt = …` совпадении stock IDs и не затрагивает archetypes/base_model.
- Acceptance2 regression v2 (`out/benchmark-openrouter-acceptance2-8x3-v2-deterministic.json`, pipeline `bfc2640c5f9773102cf3adfd7d8a4fa8b6995ab2e04ba452adff4feb5892afe5`): 100% executable/semantic/behavior (24/24), average 6,948 с вместо 20,591 с в v1. Blind regression v2 — 100% по всем метрикам (36/36), average 11,456 с.
- Acceptance3 v1 выявил потерянный explicit stock `k`, parameter shadowing и case-sensitive `Mentors`: 100% executable/semantic и 83,33% behavior. Непустой ComponentPlan теперь обязан содержать все explicit stocks, state IDs исключены из parameters, а stock-name resolution стал case-insensitive только при уникальном совпадении. Acceptance3 v2 (`out/benchmark-openrouter-acceptance3-8x3-v2-deterministic.json`, pipeline `0f5d29668df9e9bc10deeac4b877fc93798ee9a57c32243543e08cdd95d00374`): 100% executable/semantic и 95,83% behavior (23/24), average 5,415 с.
- Остаточный acceptance3 case строит дополнительный first-order каскад поверх уже третьего delay. Это component-composition ограничение, а не повод добавлять произвольный alias `luggage`. Оно вынесено в следующий этап и не скрывается из ограничений.
- Финальный unseen acceptance4 6×3 (`out/benchmark-openrouter-acceptance4-6x3-v1-deterministic.json`, pipeline `0f5d29668df9e9bc10deeac4b877fc93798ee9a57c32243543e08cdd95d00374`): 100% executable/semantic/behavior (18/18), graph consistency 100%, repair rate 27,78%, average 7,402 с. Описания и эталонное поведение были зафиксированы до запуска; это отдельный independent proof текущего pipeline, а не повтор уже виденного corpus.
- Offline suite после всех этих изменений: 211 core tests, Ruff и lock зелёные. Live-запросы выполнены только через OpenRouter `qwen/qwen3-30b-a3b-instruct-2507`, GPU не использовался. RAG/LoRA по-прежнему не начинались: сначала deterministic validation и builder, затем RAG над проверенными примерами; LoRA рассматривается только после накопления качественного text-to-model corpus.

## 26. Component composition, missing stocks и time-grid hardening (0.4.0)

- Duplicate delay consumption отклоняется при совпадающем flow или эквивалентной time constant, включая лишний first-order каскад поверх delay. Независимый outflow с другой скоростью разрешён; idempotent adapters сохранены. Добавлены regression tests на обе ситуации и bounded repair.
- Если LLM пропускает explicit stock, builder восстанавливает его только при однозначном initial value, общих units/time unit и успешно распарсенном RHS. Parameter shadowing запрещён; неоднозначные случаи продолжают отклоняться. Targeted forced spring после восстановления — 3/3.
- Непериодические inferred time settings преобразуются в divisor горизонта и кратный saveper без изменения явно заданных пользователем `time step`/`saveper`. Reagent stages после нормализации — 3/3.
- PySD округляет labels до пяти знаков. Каноническая output grid восстанавливается только при совпадении числа точек и engine rounding error ≤ 5,1e-6; общий `_validate_output` не ослаблен. Regression с 60/110 timestep возвращает 111 точек и ровно 60.
- Acceptance3 v6 (`out/benchmark-openrouter-acceptance3-8x3-v6-time-grid.json`) и acceptance4 v5 (`out/benchmark-openrouter-acceptance4-6x3-v5-time-grid.json`) достигли 100% executable/semantic/behavior/graph (24/24 и 18/18), pipeline `cff52f49177a0fa4a68470a8ac9eeadf8bd7c1b52c4c9604f32ab17c8b7a10ef`. Average duration — 10,73 и 16,822 с соответственно.
- Acceptance2 v6 (`out/benchmark-openrouter-acceptance2-8x3-v6-time-grid.json`) достиг 95,83% executable/semantic/behavior/graph (23/24), pipeline `cff52f49177a0fa4a68470a8ac9eeadf8bd7c1b52c4c9604f32ab17c8b7a10ef`. Единственный failure — массив вместо ModelBrief после bounded repair; некорректная модель не была возвращена.
- Offline suite: 218 core tests, Ruff и lock зелёные. Live-запросы выполнены только через OpenRouter 30B без GPU. RAG пока не подключался; acceptance4 v5 является no-RAG baseline для следующего A/B этапа.

## 27. Lexical RAG prototype и A/B (0.5.0)

- `build_rag_corpus.py` собирает corpus только из development independent/confirmation reports: один accepted model на description, обязательные `behavior_pass`, `semantic_pass` и непустой ComponentPlan. Получено 24 уникальных примера без acceptance/blind IDs. Corpus коммитится; пересборка требует исходные artifacts в `out/`.
- `pipeline/rag.py` реализует TF-IDF cosine retrieval по описанию и ComponentPlan без vector DB, embeddings и новых зависимостей. По умолчанию используется один полный пример, максимум 3500 context chars; обрезанный JSON не передаётся. RAG включается только через `LLM_RAG_ENABLED=1`, sources сохраняются в `generation_log`. Tests проверяют ranking, duplicate IDs, size limit, default-off, generation provenance и corpus leakage filters.
- A/B acceptance4 не входит в retrieval corpus. Оба варианта на pipeline `0cb682efa5fb968064218d2c0203c3cd3bdc0705077f56261eb9d6668a18520e` достигли 100% executable/semantic/behavior/graph (18/18). No-RAG: repair rate 11,11%, average 8,469 с; lexical RAG: repair rate 16,67%, average 16,381 с. RAG использовался во всех 18 cases, пять уникальных источников, максимум 1690 chars. Качественного преимущества не показано, увеличение latency зафиксировано как результат одного прогона без статистического вывода о причине.
- Полный offline suite после RAG prototype: 224 core tests. RAG остаётся opt-in; LoRA/fine-tuning не начинались и не оправдываются текущими результатами. Для оценки пользы на более сложных корпусах требуется отдельный baseline, а не включение RAG ради самой технологии.

## 28. Structural repair, local 30B acceptance и Vensim interoperability (0.5.0)

- Второй brief repair больше не получает malformed response в качестве якоря. Полностью совпадающие components дедуплицируются идемпотентно, конфликтные IDs не скрываются. Добавлены regressions на оба случая.
- Локальная 30B (`QuantTrio/Qwen3-VL-30B-A3B-Instruct-AWQ`, RTX 5090, concurrency=1) прошла acceptance2–4: acceptance2 — 95,83% executable/semantic/behavior (23/24), acceptance3 — 100% executable/semantic и 87,5% behavior (21/24), acceptance4 — 100% (18/18). Pipeline hash — `7ee6697c02f943c771b19ae5273b0b9b0972ffe574e7ced198a6b02dcd916405`. Average duration — 14,008/21,898/11,714 с. Один derivative-topology mismatch отклонён; luggage composition содержит две stocks и не исправляется неоднозначным alias.
- Vensim inline `~~|` нормализуется только вне quoted names. Добавлены dimensions, indexed references, per-element constants/auxiliaries и numeric multidimensional arrays. Element-specific stock derivatives, nested array assignment, macros и `:EXCEPT:` не поддерживаются явно.
- Stock-free function models выполняются без dummy stocks; flow-based models по-прежнему требуют stock. Non-stock `ArrayExpression` экспортируется в отдельные per-element equations, поскольку PySD не принимает произвольные expression arrays. Unary power precedence исправлен для `(-Time)^n` и `-Time^n`.
- PySD output читается через base variable names и `flatten_output=False`; subscripted DataArray разворачивается по elements, включая wildcard dimensions `dim!`. Runtime naming соответствует export. Reference timestamps с четырёхзначным округлением сопоставляются с фактическими grid points при abs tolerance 5,1e-5 без изменения `rtol/atol` значений.
- SDXorg (`out/sdx-vensim-v14-timestamp.json`): 154 модели, 148 с эталоном, 35 imported, 35 simulated, 34 matched. До изменений было 16/16/15. Rössler сохраняет 52 failed points возле нуля; adaptive RK4/DOP853 расходится сильнее и не используется для маскировки численной несовместимости.
- Полный offline suite: 231 core, 20 backend и 12 frontend tests; Ruff, Biome, TypeScript, lock-проверки и production frontend build зелёные. GPU использовался только для локальной 30B acceptance; импорт и SDXorg не требуют GPU.

## 29. Extended Vensim interoperability и robustness (0.6.0)

- `:EXCEPT:` поддерживает wildcard и несколько исключений. Alternative subscript lists объединяются по фактическим элементам, включая subset/superset, complementary subranges и aliases. Непокрытые или неоднозначные assignments отклоняются. Частичные диапазоны представляются явными IR dimensions без заполнения отсутствующих элементов фиктивными нулями.
- Numeric multidimensional/partial arrays, element-specific stock derivatives и mixed fixed/wildcard indices раскрываются в scalar per-element equations; агрегаты `SUM/PROD/VMIN/VMAX` сохраняют wildcard semantics. Multiword numeric indices и equivalent dimensions обрабатываются; две одинаковые оси одной переменной не склеиваются.
- `pipeline/vensim_macros.py` разворачивает expression/stock/local/nested macros до основного parser с идентификаторной подстановкой, ограничением глубины и размера. Рекурсия, circular locals и неверное число аргументов дают actionable errors.
- Итоговый SDXorg (`out/sdx-vensim-v21-macros.json`): 154 модели, 148 с эталоном, **63 imported, 63 simulated, 62 matched** при `rtol=1e-3`, `atol=1e-5`. Все прежние совпадения сохранены. Это interoperability baseline, не LLM quality.
- Rössler исследован без смены допусков: float64 Euler имеет 52 failed points среди 9603 stock-точек, float32 Euler — ноль failed points и max absolute error менее 5e-5. Подтверждена reference precision; глобальное изменение solver precision не вводилось.
- Новый `benchmark_robustness_prompts.json` содержит 17 ранее не использованных cases, включая 5 expected rejections. Добавлены `outcome_pass`, `model_cases` и `expected_error_cases`; успешный expected-model outcome требует behavior pass, а не только executable JSON.
- PDE и stochastic Wiener differential equations отклоняются до LLM-запроса с `UNSUPPORTED_CAPABILITY`; явные обратные `initial_time/final_time` отклоняются. Нулевой derivative не считается vacuous self-decay, поэтому zero equilibrium исполняется; настоящий vacuous self-decay по-прежнему отклоняется. Explicit shared `state` units имеют приоритет над физическими догадками LLM.
- Полный offline suite после importer/macros и robustness fixes — 251 core test; Ruff и lockfile зелёные. Generic `time unit(s)` нормализуется в `time` без угадывания физических `minute/year`; строковые units компонентов и параметров нормализуются через strict units parser без принятия malformed типов.
- 8B Q4_K_M evaluation на RTX 5090 завершён: acceptance2 — 70,83% по всем метрикам, acceptance3 — 79,17%, acceptance4 — 61,11%; composition — 100% executable/semantic и 75% behavior (backlog stock ушёл ниже нуля). Всего 51/70 executable и semantic, 50/70 behavior; repair rate 82,86%, average 64,683 с, pipeline `62695337cf3f49127909d0cb567fa98e95d37faf98c9df854ec169f851d37f91`. Targets 90/85/85 не достигнуты, стабильная замена 30B не подтверждена. Мониторинг зафиксировал пик 80 °C и 176,91 Вт, после остановки vLLM — 225 MiB. 14B и новые live robustness/long-context отложены по решению владельца; fine-tuning не запускается.

## 30. Controlled ablation и independent evaluation framework (0.6.0)

- Добавлены три режима `benchmark.py`: `direct`, `typed_no_repair`, `full`, а также `--mode ablation` для их последовательного запуска на одном LLM и одинаковых `prompt_id/run`. Direct получает полную модель одним JSON-ответом без ModelBrief, ComponentPlan, pattern library, RAG и repair. Typed_no_repair и full используют прежний production pipeline с нулевым и ограниченным repair-бюджетом соответственно.
- Все варианты разделяют bounded AST, canonical normalization, units/topology validation, smoke simulation и exports. Это осознанный общий evaluation contract, а не выполнение произвольного LLM-кода. Direct не обязан воспроизвести внутренний `pattern_id`; эталонный pattern задаёт только semantic oracle после генерации. Артефакты рук разделены, существующий production API генерации не изменён.
- `pipeline/evaluation_protocol.json` фиксирует primary metric, три парных сравнения, exact McNemar, prompt-cluster bootstrap, Holm correction, expert review и запрет подстройки под blind corpus. Отчёты содержат SHA-256 protocol/corpus/pipeline, model и LLM settings, protocol deviations и `corpus_role=development|regression|blind`. `LLM_SEED`/`LOCAL_LLM_SEED` передаётся в OpenAI-compatible request; статистический seed отделён.
- `pipeline/evaluation.py` рассчитывает treatment-minus-baseline effect, exact McNemar p-value и 95% percentile cluster bootstrap с повторной выборкой целых prompt IDs. Holm correction применяется внутри каждой метрики для трёх сравнений. Несовпадающие corpus, pipeline, model, protocol, LLM settings или case pairs отклоняются.
- Blind expert export содержит CSV/JSONL и model/simulation artifacts без pattern/brief/repair/validation/generation-log метаданных. Private answer key отделён. Реализованы Cohen's kappa и raw agreement до adjudication, `0/1/NA`, проверка behavior/semantic противоречий; no_model исключается по умолчанию из kappa, чтобы отказы не повышали согласованность.
- `evaluate.py compare|export|agreement` повторяет анализ offline. `tests/fixtures/llm_ablation_responses.json` покрывает весь CLI без сети. Fixture-smoke подтверждён end-to-end, но независимые эксперты и adjudication ещё не выполнялись. Реальный frozen blind ablation выполнен: direct — 2,78%, typed_no_repair — 95,83% executable и 90,28% semantic/behavior, full — 97,22% executable и 90,28% semantic/behavior (24 prompts × 3). Full против direct: +94,44 п.п. executable и +87,5 п.п. semantic/behavior; full против typed_no_repair: +1,39 п.п. executable и 0 п.п. semantic/behavior, p=1,0. Экспортированы 216 annotation tasks и 141 model artifact; независимая разметка ещё требуется.
- Полный offline suite после evaluation framework — **305 core, 20 backend и 12 frontend tests**; Ruff, Biome, TypeScript, lockfiles и production frontend build зелёные. CLI `ablation → compare → export` проверен end-to-end на fixture без GPU и сети. Time-unit matcher не принимает русское «часть» за «час»; словоформы часа различаются явно.

## Этап: устойчивость генерации на OpenRouter 8B

- Для ComponentPlan добавлен opt-in `LLM_COMPONENT_STRUCTURED_OUTPUT`; default сохраняет JSON-only для несовместимых providers. `OPENROUTER_PROVIDER_ORDER`, `allow_fallbacks` и `require_parameters` фиксируют endpoint без скрытой смены модели или провайдера. LLM settings, включая component schema и provider options, записываются в benchmark metadata.
- Для явных ODE устранены stock/parameter shadowing и потеря последнего уравнения с финальной точкой или запятой на верхнем уровне. Selector использует границы слов и не подставляет archetype с несовместимым числом stocks. Numeric literal units выводятся из ограничений уравнения с консервативным fallback; `seconds`/`second` канонизируются через существующий unit alias registry.
- Scheduled flows поддерживают signed net inflow, но не отрицательный однонаправленный outflow. Cloud/variable collisions устраняются без изменения topology. Полностью идентичные shared parameters объединяются, конфликтующие отклоняются.
- Delay composition отклоняет disconnected terminal, vacuous zero-input buffers и прямой scheduled input в обход delay. Только полностью совпадающие scheduled inputs и аналитически эквивалентные polynomial terminal adapters нормализуются в один delay; несовпадающие процессы не удаляются.
- Opt-in `LLM_PATTERN_SHORTCUT=1` использует любой validated archetype без LLM только если все числа описания принадлежат pattern и нет конфликта временных/физических единиц. Пользовательские числа отключают shortcut. Для Lorenz/Van der Pol/Duffing, SIRS и student club canonical flows/auxiliaries дополняются из pattern с сохранением initial/constants. Настройка по умолчанию выключена и записывается в `llm_settings`.
- Inferred `time_step` ограничивается `delay_time/4` для сохранения third-order delay и `1/(50*r*max(1,r*T))` для self-decay с учётом накопленной ошибки Euler. Внутренние шаги ограничены 10000 на модель. Явный пользовательский `time_step` не перезаписывается. Redundant ODE parameters удаляются только при совпадении абсолютного значения с numeric coefficient, остальные unused отклоняются.
- Qwen3-VL-8B baseline: 86,36% executable/semantic/behavior, далее повторяющиеся upstream 429 у единственного Parasail endpoint. Llama-3.1-8B: 36,36%/31,82% без component schema и 59,09%/54,55% со schema. Ministral-8B-2512 baseline: **90,91% executable/semantic и 86,36% behavior** на 22 development/regression cases. Эти результаты не смешиваются и не являются самостоятельным confirmatory доказательством.
- `benchmark_8b_stress_prompts.json` содержит 28 development cases. Отдельный `benchmark_confirmatory_8b_v2_prompts.json` содержит 24 cases и заморожен SHA-256 `36f21c904440acd7dc0e25911d41e5a78c9a81a3734a9d0b517b7b2e4391be18`. Для него выполнен реальный ablation direct/typed_no_repair/full на Ministral с artifacts, blind expert export и protocol defaults. GPU и 14B не используются. Отчёт — `out/openrouter-ministral8b-ablation-v2.json`, annotations — `out/openrouter-ministral8b-annotations-v2/`.
- Frozen regression на pipeline `a5fc3038a94ea8860b80363e3f3e4d190b4bec339312d74d01f5af5d0a7bb8ff`: acceptance2 — 100% по всем метрикам, acceptance3 — 79,17%, acceptance4 — 100%; сводно 61/66 = **92,42% executable/semantic/behavior**. Stress 28 и original 26 — **100% по всем метрикам**. Acceptance3 остаётся отдельным слабым местом, но цели по сводному corpus выполнены. Реальный blind ablation начат после этих проверок; его результаты не используются для подстройки.

## 31. Dynamic local 8B/30B routing (0.6.0)

- `LLM_DYNAMIC_ROUTING=1` включает opt-in `DynamicLLM` только для local/vLLM provider. Перед
  каждой полной генерацией `NvidiaSMIMonitor` получает total/used/free MiB для выбранного GPU;
  при `free >= LLM_LARGE_MIN_FREE_MIB` выбирается large target, иначе small. Для remote WSL
  поддерживаются отдельные SSH target/port и явный путь к `nvidia-smi`; секреты и адрес ноутбука
  не входят в репозиторий.
- Выбранный client закрепляется на все стадии одной модели. При transport timeout, HTTP
  408/409/425/429 или 5xx router повторяет всю операцию на другом local target, а не продолжает
  сформированный brief/components другой моделью. HTTP 400, `LLMResponseError`, Pydantic и
  `ModelValidationError` не считаются transient и не вызывают скрытую подмену. Cloud target
  доступен только при `LLM_DYNAMIC_CLOUD_FALLBACK=1`; при недоступном VRAM без этого флага
  возвращается ошибка конфигурации.
- `generate.py` и `chat.py` добавляют `manifest.llm_routing`; `routing.json`, `generation_log`
  и отдельные `attempt_<n>_<role>` workdirs сохраняют выбранную модель, VRAM и failed attempts.
  Обычный `LLM_DYNAMIC_ROUTING=0` путь не получает новых обязательных env и сохраняет прежнее
  поведение. Backend продолжает обращаться только к gen-api; routing остаётся внутри core.
- Добавлены unit/integration tests для high/low VRAM, полного restart, transient classification,
  запрета schema/semantic fallback, optional cloud, default-off и route в сохранённой chat-модели.
  Полный core suite — **318 tests**, Ruff проходит. Compose overlay
  `docker-compose.local-llm-dynamic.yml` не включён по умолчанию.
- GPU limitation: на RTX 5090 Laptop 24 GB проверенная 30B VL AWQ требует около 20,6 GiB после
  инициализации при max context 4096. Попытка `gpu_memory_utilization=0.73` отклонена vLLM с
  `No available memory for the cache blocks`. Поэтому одновременное размещение этой 30B и 8B
  GGUF не заявляется; реальные endpoint/generation проверки выполняются последовательно.
  Для production dual mode нужны другие веса/больше VRAM/несколько GPU и отдельный profiling.
- Реальный smoke на RTX 5090: 30B vLLM (max context 8192, memory utilization 0.88) завершил
  dynamic generation за 232,599 с с failed small attempt и `validation=passed`; 8B Q4_K_M через
  llama.cpp CUDA завершил dynamic generation за 44,806 с с failed large attempt и `validation=passed`.
  Маршруты сохранены в `out/dynamic-large-route/manifest.json` и
  `out/dynamic-small-route-v2/manifest.json`. vLLM 0.30.0 не поддерживает GGUF loader, поэтому
  small runtime — llama.cpp, а не второй vLLM. Первая попытка small с max output 2048 была
  отклонена как truncated; повтор с 4096 прошёл без изменения semantic checks. Per-target
  `LOCAL_LLM_LARGE_MAX_TOKENS` и `LOCAL_LLM_SMALL_MAX_TOKENS` добавлены для dynamic mode.
  Одновременное размещение на 24 GB по-прежнему не заявляется.
  Отдельный high-VRAM smoke при `free=3540 MiB` и `threshold=3000 MiB` выбрал large напрямую,
  получил `{"ok": true}` и `fallback=false`; это подтверждает реальный VRAM-based selection,
  а не только mock-решение.

## 32. Controlled local 8B и evaluation hardening (0.6.1)

- На commit `d7ee55d505d0f3bb360ae5adc4156e956ff6cee9` выполнен frozen blind
  ablation Qwen3-8B-Q4_K_M через llama.cpp: 24 prompts × 3 runs × 3 arms, 216 cases,
  pipeline `cfc09986bc008ec74628ff54efeff4a1bcc319611601c52962f8e0fcd77c844e`.
  Direct — 2,78% по всем метрикам; typed_no_repair — 73,61% executable,
  69,44% semantic, 68,06% behavior; full — **94,44% executable, 87,50% semantic,
  84,72% behavior**, repair rate 26,39%, average 30,988 с. Behavior ниже target 85%
  на 0,28 п.п.; генератор по этому blind corpus не настраивался.
- Full против typed_no_repair даёт +20,83 п.п. executable, +18,06 п.п. semantic
  и +16,67 п.п. behavior (95% cluster CI [8,33; 26,39] п.п., Holm p=0,000488).
  Во всех сравнениях 72 пары, inference seeds 2026/2027/2028 совпадают;
  protocol deviations и infrastructure errors отсутствуют. Проверены 216 case/prompt
  artifacts и 123 полных model/simulation комплекта. Сформировано 216 заданий для
  независимой разметки, но люди-эксперты ещё не участвовали.
- `evaluate.py compare-models` добавляет сравнение разных моделей на идентичных
  prompt/run/seed и одном pipeline. Фактический сопоставимый 30B-запуск по решению
  владельца отложен, поэтому вывода о размере модели эта серия не делает.
  После 8B evaluation GPU-сервер и monitor остановлены; активных CUDA-процессов нет.
- `backend/tests/live_e2e.py` проверяет реальный REST product flow, включая OTP,
  refresh, контекстные сообщения, версии, simulation, exports и ownership.
  Изолированный прогон — 46 HTTP steps и 28/28 checks; основной стек не изменялся.
  Полный offline suite — **319 core, 20 backend и 12 frontend tests**; Ruff, Biome,
  TypeScript, lockfiles и production frontend build проходят. Подробности и hashes —
  `evaluation/controlled-local-qwen3.json`.

## 33. Controlled local 30B и сравнение checkpoint (0.6.2)

- Выполнен follow-up только для Qwen3-30B-A3B-Q4_K_M на неизменном source `d7ee55d`,
  pipeline `cfc09986bc008ec74628ff54efeff4a1bcc319611601c52962f8e0fcd77c844e`,
  corpus/protocol и llama.cpp settings из раздела 32. Все 216 случаев завершены без
  infrastructure errors и protocol deviations; 8B endpoint в этой серии не запускался.
  Direct — 1,39% по всем метрикам; typed_no_repair — 77,78% executable, 70,83%
  semantic и 69,44% behavior; full — **98,61% executable, 90,28% semantic и
  88,89% behavior**, repair rate 20,83%, average 16,532 с. Targets 90/85/85 пройдены;
  graph=98,61% не достигает отдельного reference target 100%.
- Full против typed_no_repair: +20,83 п.п. executable и +19,44 п.п. semantic/behavior,
  15/14/14 улучшённых и ни одной ухудшившейся пары. Для behavior 95% cluster CI —
  [8,33; 31,94] п.п., Holm p=0,000122. Результат подтверждает эффект bounded repair,
  но не обобщает его на другие модели и предметные области.
- Парное 30B − 8B в full: +4,17 п.п. executable, +2,78 п.п. semantic и +4,17 п.п.
  behavior. Для последнего 5 пар улучшились, 2 ухудшились, CI [−1,39; 11,11] п.п.,
  exact McNemar p=0,453125, Holm p=1,0. Все full-метрики после correction имеют
  p=1,0, поэтому превосходство 30B не заявляется. Это dense 8B против MoE 30B-A3B,
  а не изолированный эксперимент по числу параметров. Среднее время full ниже у 30B
  (16,532 против 30,988 с), но latency significance test не проводился.
- Проверены все 216 case/prompt artifacts и 128 model/simulation комплектов;
  local/remote raw SHA-256 совпадает. Failure groups: три managed forest с
  `logistic_growth` вместо `renewable_resource`, три relaxation cycle без требуемого
  archetype/behavior, parcel с финальным buffer −2 и short infusion с конфликтом
  `Clearance_flow_coefficient`/`Clearance_flow`. Никакой подстройки под corpus нет;
  следующие исправления требуют regression и нового unseen corpus.
- Сформированы 216 blind annotation tasks; два независимых эксперта и adjudication
  не выполнялись. Манифест — `evaluation/controlled-local-qwen3-30b.json`,
  полная статистика — `evaluation/controlled-local-qwen3-30b-paired-analysis.json` и
  `evaluation/controlled-local-qwen3-model-comparison.json`. Пик — 19 216 MiB VRAM,
  75 °C, 170,87 Вт. После завершения server/monitor остановлены, evaluation-контейнеры
  удалены, активных CUDA-процессов нет; GPU далее в этой серии не используется.
  Offline suite — 319 core, 20 backend и 12 frontend tests, lint/lock/build зелёные.

## 34. Deterministic component hardening и expert archive (0.6.2)

- Archetype scoring больше не удваивает вес вложенных тегов (`carrying capacity`
  и `capacity`), русское основание `ван дер пол` поддерживает склонения. Это общие
  правила, а не benchmark-specific идентификаторы. На сохранённых описаниях forest
  выбирается `renewable_resource`, Van der Pol — `van_der_pol_oscillator`.
- `normalize_component_payload` удаляет `first_order`, который повторяет outflow
  `conditional_inflow`, только при совпадении механизма и коэффициента; взаимно
  обратные coefficient/time constant поддержаны. Оставшиеся конфликты получают
  явную `duplicate conditional outflow` ошибку вместо позднего duplicate ID.
- Для queue неявный timestep ограничен `service_time/4`, а `build_components`
  отклоняет явный timestep больше `service_time`. `_validate_output` проверяет
  bounds всех stocks, включая subscripted series: error отклоняет нарушение, warn
  добавляет warning, значения не подменяются clamp. Сохранённый short infusion
  план нормализуется к одному компоненту, parcel имеет timestep 0,0625 и
  неотрицательный финал около 2,05e-24. Это не новый benchmark.
- Полный controlled archive и отдельный публичный expert archive имеют SHA-256 в
  `evaluation/`. Объединённый expert package содержит 432 задания и 251 artifact
  в анонимизированных A/B группах без answer keys. Два человека-эксперта остаются
  необходимыми; автоматическая разметка не считается независимой.
- Production profile находится в корне и не меняет generation CLI/API contracts.
  Полный offline suite содержит дополнительные regressions на component dedup,
  конфликт коэффициентов, queue timestep, bounds и archetype selection. GPU не
  использовался; будущие проценты определяются только новым frozen corpus.

## 35. Cluster inference и post-hoc стратификация (Unreleased)

- `pipeline/evaluation.py` добавляет точный cluster sign-flip permutation с единицей
  кластеризации `prompt_id`; все повторы prompt остаются внутри одного кластера.
  Для 24 prompts перебираются 16 777 216 assignments. Holm применяется к новому
  `cluster_permutation.pvalue`, старый case-level McNemar сохранён как legacy.
- `evaluate.py stratify` принимает несколько `--report LABEL=PATH`, prompts и отдельный
  posthoc_stratification document. Проверяются покрытие prompts, общий corpus hash,
  одинаковые arm cases и SHA-256 источников. Результат включает executable/semantic/
  behavior по стратам и число `pattern.json` shortcuts; статус всегда
  `post_hoc_descriptive_not_confirmatory`.
- Для всех трёх моделей archetype behavior равен 18/24 в typed_no_repair и full;
  shortcut используется в 21/24. Следовательно, ablation оценивает совокупный
  typed/pattern pipeline, а не изолированный typed IR или открытую LLM-генерацию.
  Новые no-shortcut и budget-matched сравнения относятся к следующему эксперименту.
- Файлы `evaluation/*cluster-reanalysis.json`, `posthoc-strata-v1.json` и
  `posthoc-stratified-analysis.json` воспроизводятся offline; raw reports и старые
  analysis сохранены. Проверки и обновлённые команды отражены в README и дипломе.

## 36. Reference protocol и объективные инварианты (Unreleased)

- `reference_evaluation.py` строит ModelDocument из заранее заданной спецификации и
  вычисляет отдельные `reference_stock_set_pass`, `constant_set`, `constants`, `initial`,
  `units`, `derivative`, `time`, `trajectory` и общий `reference_pass`. Производные
  проверяются существующим численным ODE probe, траектории — DOP853 reference с
  `rtol=1e-10`, `atol=1e-12` и индивидуальными допусками сравнения. Неполный horizon
  отклоняется. Ожидаемый negative-control error должен совпадать с кодом.
- Source-backed corpus содержит SIR, Lotka–Volterra, Michaelis–Menten, Bateman, Bass,
  теплообмен, осциллятор и units-negative control. Публикации указаны в каждом prompt;
  преобразование в задания выполнено проектом и не выдаётся за внешнюю экспертную разметку.
- `direct.py` поддерживает bounded repair с общим budget для исходного JSON, validation и
  smoke. `generate_model` имеет опциональные `use_pattern_shortcut/use_pattern_library`;
  pattern-only не вызывает LLM. Новые режимы изолированы в отдельном reference protocol,
  который сравнивает direct/direct+repair, direct/typed no patterns, typed±repair,
  pattern-only/full hybrid и typed+repair/full hybrid.
- Reference fixture smoke выполнен на 8×6=48 cases с 48 artifacts и нулём infrastructure
  errors. Все reference rates нулевые из-за намеренно нерелевантного fixture; это проверка
  отклонения и wiring. Нет новых LLM/GPU результатов. Метаморфические tests и существующие
  round-trips подтверждают численные инварианты. Human evaluation не требуется и не имитируется.

## 37. Verified model facts, numerical equilibria и usage (Unreleased)

- Добавлен `model_analysis.py`: canonical AST summary, nonlinear term extraction и numerical
  equilibrium candidates с finite-difference Jacobian/eigenvalues. Метод ограничен автономными
  scalar ODE с 1–6 stocks; forced/time-dependent models получают `non_autonomous`, неподдерживаемые
  capabilities отклоняются. Никаких утверждений о полноте поиска или глобальной устойчивости нет.
- `ConversationRequest.analysis_models` содержит до 12 документов от backend; verified numerical
  report использует до четырёх уникальных версий. Broad model-fact и numerical-analysis answers
  становятся детерминированными, а не переписывают числа из LLM. Update/generate behavior не меняется.
- `capture_llm_calls` изолирует metadata через ContextVar. CLI manifests и `llm_usage.json`
  содержат per-call stage/model/provider/request id/finish reason/usage/reasoning count и totals.
  Reasoning content не записывается. Error manifests также сохраняются; core job читает manifest
  независимо от return code. Новые зависимости не добавлялись.
- Tests покрывают rho=28/14 Lorenz, origin и C±, forced rejection, deterministic chat override,
  version comparison artifact, success/error CLI usage и отсутствие reasoning text в metadata.
