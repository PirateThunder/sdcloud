# Changelog

Все заметные изменения sdCloud. Новые записи добавляются выше предыдущих;
исторические записи не переписываются.

Формат версий: `MAJOR.MINOR.PATCH` (0.x — до публичного запуска).
Версии компонентов хранятся в `generation_core/version.py`,
`backend/pyproject.toml` и `frontend/package.json` и обновляются синхронно.
Коммиты с заметными изменениями — с версией в сообщении: `x.y.z - что сделано`.
Для каждой записи указываем изменения, затронутые модули и выполненные проверки.

## 0.7.0 — 2026-12-07

- **Публичный REST API v1**: добавлен изолированный `/public/v1` с API keys и scopes,
  единым error envelope, пагинацией, идемпотентностью, rate/active limits и ownership.
  Реализованы генерация, беседы с `auto|answer|update`, версии, simulations, retry,
  JSON/Python/Vensim/XMILE/CSV exports, AST facts и numerical equilibria. Отдельные
  OpenAPI/Scalar не содержат внутренних auth/gen-api endpoints; Caddy публикует на API-host
  только `/public/*`, `/health` и `/ready`. Идемпотентность сохраняется на срок жизни
  операции, а не удаляется через 24 часа. Production rollout выполнен на стенде.
- **MCP, skill и installer**: добавлен Node 20+ MCP-сервер на официальном SDK 1.32.2,
  18 инструментов, ограниченное ожидание без повторного POST, progress и atomic exports
  без скрытой перезаписи. Источник skill — `skills/sdcloud-system-dynamics`; distribution
  синхронизируется по manifest/SHA-256 перед frontend build. Installer работает без sudo,
  использует npm ci/lockfile и не печатает ключи. Пакет `@sdcloudai/mcp` не опубликован.
- **Frontend для интеграций**: добавлены `/api-keys` с one-time reveal/copy/revoke и
  публичный `/developers` quickstart. Полный ключ не сохраняется в localStorage и удаляется
  из DOM после закрытия modal. Проверяются hash-only хранение, scopes, replay/conflict,
  quotas, modes, exports, ownership, MCP tools/list, timeout, installer и executable symlink.
  Все запуски тестов используют fixtures/mock REST, без новых LLM-расходов.
  Проверки: **350 core, 29 backend и 13 frontend tests**, 9 MCP/CLI/installer tests;
  Ruff, Biome, TypeScript, Next.js и Docker frontend builds зелёные. Alembic migration
  upgrade/downgrade/upgrade, production Compose/Caddy preflight на отдельном fixture env
  прошли. Production обновлён до 0.7.0 после backup PostgreSQL; health/ready,
  OpenAPI/docs, unauthorized 401, internal API 404 и доступность key management проверены.
  Однострочник реально установил MCP и skill в чистый временный HOME. Новая платная
  LLM-генерация и authenticated production LLM E2E в этом rollout не запускались.

## Unreleased — 2026-11-15

- **PRD публичных интеграций**: добавлен `PRD-public-api.md` — отдельный `/public/v1`,
  API keys со scopes, idempotency, quotas, canonical model/version/export endpoints,
  generations/simulations, AST facts и equilibrium analysis, публичный OpenAPI/Scalar,
  MCP-сервер, `sdcloud-system-dynamics` skill и воспроизводимый installer. Документ
  содержит security/contract tests, E2E и этапы внедрения. Это проектный план, а не
  заявление о реализованном публичном API или опубликованном npm-пакете.
- **Актуализация диплома и статьи**: добавлены production deployment, Qwen4 Lorenz case,
  narrative validity, verified AST/numerical analysis и usage. Диплом — **78 страниц и
  35 источников**, англоязычная статья — **12 страниц и 18 источников**. Оба PDF собраны,
  citations/references проверены; article overfull boxes отсутствуют. Source-backed case —
  `evaluation/production-qwen4-lorenz-case.json`; controlled rates не пересчитывались.
- **Verified scientific chat и LLM usage**: факты модели формируются из canonical AST;
  равновесия/eigenvalues вычисляются SciPy/NumPy с явными ограничениями. Backend передаёт
  canonical documents последних версий для сравнения. Core success/error manifests и
  `llm_usage.json` сохраняют per-call usage, upstream provider и reasoning token count без
  reasoning text. Добавлены regression tests для Lorenz rho=28/14, forced model, deterministic
  chat answers, version artifacts и CLI usage. Это tooling change, не новый quality benchmark.
  Полные проверки: **346 core и 22 backend tests**, Ruff core/backend, `git diff --check`;
  реальный `chat.py` CLI smoke с двумя canonical versions и всеми четырьмя сохранёнными
  Lorenz-документами прошёл. Изменения развёрнуты на production; verified responses,
  analysis/usage artifacts и отсутствие новых версий при answer подтверждены smoke.
- **Локальный и production deployment**: добавлены Caddy-маршруты для `sdcloudai.fun`,
  `www`, `app` и `api`, а также локальные `*.localhost:8080`. App-пути направляются на
  отдельный поддомен; `generation_core`, PostgreSQL и Redis наружу не публикуются.
  Добавлены `docker-compose.local.yml`, `deploy/production.env.example`, preflight обоих
  профилей и единый `--env-file` для запуска/backup. Production workers и watchdogs
  запрещают dev OTP; generation worker по умолчанию использует concurrency 1.
  Production DB/Redis/work/Caddy volumes отделены от локальных. Оба preflight,
  Docker production frontend build и изолированный local Compose smoke прошли.
  Реальный VPS deployment, DNS/ACME, Beget SMTP/OTP и полный публичный product E2E
  впоследствии выполнены; стенд доступен на `sdcloudai.fun`.
- **Англоязычная научная статья**: добавлена `paper/articles/hybrid-sd-generation/main.tex`
  о hybrid constrained generation и bounded repair. Использованы только controlled
  результаты; post-hoc strata, ограничения pattern shortcut и отсутствие человеческой
  оценки раскрыты явно. Первоначальный PDF — 10 страниц, 15 источников; актуальная
  расширенная версия указана в записи выше. Некорректный 63-символьный Ministral pipeline
  identifier отмечен в разделе воспроизводимости; исходный analysis JSON не изменялся.
- **Reference-based evaluation без обязательных экспертов**: добавлены source-backed corpus,
  `reference_evaluation.py` и отдельный `reference_evaluation_protocol.json`. Метрики
  проверяют stocks/constants, коэффициенты, начальные значения, units, ОДУ, время и
  DOP853-reference траектории; negative control требует точный код отказа. Семь эталонов
  проходят self-check. Это не доказательство свободной семантической корректности.
- **Новые controlled ветви**: `reference_ablation` включает direct, direct+shared-budget
  repair, typed без patterns ±repair, pattern-only без LLM fallback и full hybrid.
  Добавлены metamorphic tests для rename/permutation/equivalent expression/time scaling;
  существующие Vensim/XMILE round-trips сохранены. Fixture E2E — 48 cases/artifacts,
  нулевые infrastructure errors; нерелевантный fixture имеет нулевые reference rates,
  что не является оценкой LLM. Манифест — `evaluation/reference-protocol-fixture-smoke.json`.
- **Объективные выводы без людей**: экспертная аннотация стала необязательным расширением
  для открытых описаний, а не блокирующим этапом. Human agreement не заявляется.
  Диплом дополнен reference-методом, corpus и протоколом; основной шрифт — Times New Roman.
  Титульный лист и задание должны быть получены из ИСУ и не имитируются.

- **Cluster-aware inference**: в `evaluate.py compare|compare-models` добавлена точная
  cluster sign-flip permutation по всем `2^24` prompt assignments. Основной вывод
  использует `cluster_permutation_holm_pvalue`; case-level McNemar сохранён только как
  legacy descriptive statistic. Для behavior repair новые Holm p-values — 0,00390625
  у Qwen3-8B и 0,0078125 у Qwen3-30B-A3B; преимущество 30B остаётся незначимым.
- **Post-hoc стратификация**: `evaluate.py stratify` воспроизводит анализ archetype,
  явных ОДУ и components по отдельному `evaluation/posthoc-strata-v1.json`. У всех
  трёх моделей behavior на archetype — 18/24 в typed_no_repair и full, при этом
  21/24 cases строится deterministic pattern shortcut. Результат явно помечен
  `post_hoc_descriptive_not_confirmatory`; изолированный эффект typed IR не заявляется.
- **Диплом и документация**: добавлены RQ вместо ретроспективных H1–H3, DAVID в
  related work, stage-level temperatures, cluster reanalysis и атрибуция результатов.
  Обновлены README, PRD и команды воспроизведения. Исходные raw reports, corpus,
  protocol и исторические analysis не изменялись; новые checksums находятся в
  `evaluation/methodological-reanalysis.sha256`.
- **Проверки без LLM/GPU**: **339 core, 22 backend и 12 frontend tests** прошли;
  Ruff, Biome, TypeScript, lockfile checks и production frontend build зелёные.
  PDF — 70 страниц, 31 источник, Times New Roman встроен, LaTeX errors и undefined
  citations отсутствуют; обычные typography/font warnings остаются. Browser E2E не
  перезапускался. Экспертная аннотация является опциональным расширением и не
  требуется для reference-based выводов; human agreement не заявляется.

## 0.6.2 — 2026-11-09

- **Post-benchmark hardening**: исправлены double-count вложенных тегов archetype,
  русская морфология Van der Pol, эквивалентный duplicate outflow
  `conditional_inflow`/`first_order`, queue timestep и проверка stock bounds после
  симуляции. Конфликт коэффициентов по-прежнему отклоняется; скрытого clamp нет.
  Сохранённые short infusion и parcel plans прошли targeted regression без LLM/GPU:
  один компонент/уникальные IDs и неотрицательная очередь с финалом около 2,05e-24.
  Это не новый controlled benchmark и не основание пересчитывать прежние проценты.
- **Archives и независимая оценка**: полный owner archive сохранён как
  `out/archives/sdcloud-controlled-qwen3-0.6.2.tar.gz` (36,5 MB, 4787 members),
  SHA-256 — `evaluation/controlled-local-qwen3-artifacts.sha256`. Публичный
  `sdcloud-expert-review-0.6.2.tar.gz` содержит 432 задания и 251 model artifact
  в анонимизированных группах A/B без answer keys; приватное соответствие находится
  только в отдельном архиве владельца. Два человека-эксперта и adjudication остаются
  `pending_human_annotation`.
- **Production profile**: добавлены `docker-compose.production.yml` и `deploy/Caddyfile`
  с pinned Caddy 2.10.2, автоматическим HTTPS, healthchecks, resource limits и log
  rotation. Dev OTP запрещён, backend fail-fast требует SMTP host/from вне local/test.
  `deploy/check-production.sh` проверяет секреты, CORS, Compose и Caddyfile без запуска;
  `deploy/backup.sh` сохраняет обе PostgreSQL-базы и checksums, не удаляя старые копии.
  Внешний deployment, реальный DNS/ACME и SMTP не выполнялись.
- **Диплом**: добавлены post-benchmark hardening, llama.cpp citation, архивы и
  анонимизированный пакет для экспертов. Обновлены методические ограничения и
  команды воспроизведения; PDF содержит 65 страниц.

- **Controlled локальная 30B**: на неизменных source `d7ee55d`, frozen corpus,
  protocol и llama.cpp settings из серии 8B выполнен отдельный ablation только
  Qwen3-30B-A3B-Q4_K_M: **216 cases**. Direct — 1,39% по всем метрикам;
  typed_no_repair — 77,78% executable, 70,83% semantic и 69,44% behavior; full —
  **98,61% executable, 90,28% semantic и 88,89% behavior** при repair rate 20,83%
  и average 16,532 с. Все point-estimate targets 90/85/85 пройдены; graph — 98,61%.
  Protocol deviations и infrastructure errors отсутствуют.
- **Эффект repair**: full против typed_no_repair дал +20,83 п.п. executable,
  +19,44 п.п. semantic и +19,44 п.п. behavior без ухудшившихся пар.
  Для behavior 95% cluster CI — [8,33; 31,94] п.п., Holm p=0,000122.
- **Paired 8B/30B comparison**: в full разница 30B − 8B составила +4,17 п.п.
  executable, +2,78 п.п. semantic и +4,17 п.п. behavior. Для behavior CI —
  [−1,39; 11,11] п.п., exact McNemar p=0,453125, Holm p=1,0; остальные
  full-метрики также имеют Holm p=1,0. Прохождение targets не интерпретируется
  как доказанное превосходство 30B. Dense 8B и MoE 30B-A3B — разные архитектуры,
  поэтому чистый scaling effect не идентифицирован. Среднее full latency ниже у 30B
  (16,532 против 30,988 с), но статистический latency test не проводился.
- **Artifacts и failure analysis**: проверены все 216 case/prompt artifacts и
  128 model/simulation комплектов; SHA-256 local/remote raw report совпали.
  Остались восемь behavior failures: managed forest (3), relaxation cycle (3),
  отрицательный parcel buffer (1) и duplicate component identifier в short infusion (1).
  Сформированы 216 blind annotation tasks; два независимых эксперта, Cohen's kappa
  и adjudication остаются `pending_human_annotation`. Будущие исправления потребуют
  нового unseen corpus, а не подстройки под раскрытые случаи.
- **GPU cleanup**: пик мониторинга — 19 216 MiB VRAM, 75 °C и 170,87 Вт.
  После единственной 30B-серии inference-сервер и monitor автоматически остановлены,
  evaluation-контейнеры удалены. Активных CUDA-процессов нет; наблюдалось
  487 MiB used / 23 651 MiB free. Дополнительные GPU-запуски не выполняются.
- **Документация**: манифест — `evaluation/controlled-local-qwen3-30b.json`,
  статистика — `evaluation/controlled-local-qwen3-30b-paired-analysis.json` и
  `evaluation/controlled-local-qwen3-model-comparison.json`. Обновлены README, PRD
  и экспериментальные разделы диплома; ограничения сравнения сохранены явно.
- **Проверки**: **325 core, 22 backend и 12 frontend tests**; Ruff, Biome,
  TypeScript, `uv lock --check` и production frontend build зелёные. Production
  preflight принимает безопасную тестовую конфигурацию и отклоняет неполную;
  изолированный smoke подтвердил `version=0.6.2`, `/ready`, frontend 200,
  OpenAPI 404 и два валидных PostgreSQL backup. PDF — 65 страниц, 23 источника,
  неопределённых или неиспользуемых ссылок нет.

## 0.6.1 — 2026-11-08

- **Controlled локальная 8B**: на источнике `d7ee55d` выполнен frozen blind ablation
  Qwen3-8B-Q4_K_M через llama.cpp CUDA: 24 prompts × 3 runs × 3 arms = **216 cases**.
  Direct — 2,78% по всем метрикам; typed без repair — 73,61% executable,
  69,44% semantic и 68,06% behavior; full — **94,44% executable, 87,50% semantic и
  84,72% behavior** при repair rate 26,39% и average 30,988 с. Порог behavior 85%
  формально не достигнут на 0,28 п.п. (61/72 вместо необходимых 62/72).
  Infrastructure errors — 0; protocol deviations отсутствуют.
- **Парный анализ**: full против typed_no_repair дал +20,83 п.п. executable,
  +18,06 п.п. semantic и +16,67 п.п. behavior без ухудшившихся пар.
  Для behavior 95% cluster CI — [8,33; 26,39] п.п., exact McNemar с Holm correction
  p=0,000488. Все 72 пары каждого сравнения имеют одинаковые inference seeds
  2026/2027/2028. Это результат конкретной 8B, quantization и runtime, а не
  доказательство универсальности или преимущества над 30B.
- **Ограничение эксперимента**: по решению владельца сопоставимый 30B-запуск отложен.
  После 8B evaluation-сервер и monitor остановлены; активных CUDA-процессов нет,
  VRAM — 513 MiB used / 23 625 MiB free. Пик мониторинга — 6536 MiB, 78 °C,
  172,97 Вт. Скачанные 30B-веса сохранены для следующего раза.
- **Failure analysis и экспертный пакет**: проверены все 216 case/prompt artifacts
  и 123 model/simulation пары для исполняемых случаев. Сформированы 216 blind
  annotation tasks; сохранены archetype mismatch, units, truncation и behavior
  failures без подстройки генератора под frozen corpus. Два независимых эксперта,
  Cohen's kappa и adjudication остаются `pending_human_annotation`.
  Манифест — `evaluation/controlled-local-qwen3.json`, парные результаты —
  `evaluation/controlled-local-qwen3-paired-analysis.json`; большие raw artifacts
  остаются в gitignored `generation_core/out/`.
- **Evaluation hardening**: `evaluate.py compare-models` сравнивает одинаковые
  prompt/run/seed пары у разных моделей на одном pipeline и отклоняет несовпадение
  corpus/protocol/LLM settings. Проверка одинаковых inference seeds добавлена и в
  парный ablation. Это инструмент для будущего 30B-сравнения, а не выполненное сравнение.
- **Продуктовый E2E**: добавлен `backend/tests/live_e2e.py` для настоящего REST
  сценария OTP/refresh → три сообщения → две версии → simulation → три exports →
  ownership. Изолированный стек дал **46 HTTP steps и 28/28 checks**; `GEN_HOST_PORT`
  позволяет запускать его без конфликта с основным окружением. Ранее также пройдены
  2/2 browser E2E. Отчёт — `backend/.test_tmp/rest-e2e-current.json`.
- **Диплом**: обновлены экспериментальная глава, заключение, конфигурация llama.cpp,
  протокол аннотации и команды воспроизведения. Независимая экспертная оценка и
  controlled 30B явно сохранены как ограничения.
- **Проверки**: **319 core, 20 backend и 12 frontend tests**; Ruff, Biome,
  TypeScript, `uv lock --check` и production frontend build зелёные.

## 0.6.0 — 2026-11-08

- **Opt-in dynamic local LLM routing**: добавлен `pipeline/routing.py` для выбора 8B/30B по
  свободной VRAM при каждой генерации. Модель закрепляется на весь pipeline; transient provider
  errors повторяют всю операцию на другой модели, schema/semantic errors не скрываются. Маршрут,
  VRAM и failed attempts записываются в trace/manifest; старый provider без
  `LLM_DYNAMIC_ROUTING=1` не изменён. Добавлены SSH/nvidia-smi monitor, optional explicit cloud
  fallback, Compose overlay и 26 unit/integration tests. GPU-проверка RTX 5090 выполняется
  последовательно: dual-профиль 30B VL AWQ + 8B GGUF на 24 GB не подтверждён, первая попытка
  30B с memory utilization 0.73 не оставила KV-cache. Реальные последовательные smoke-тесты
  подтвердили 30B vLLM (232,599 с) и 8B GGUF через llama.cpp CUDA (44,806 с), обе с
  `validation=passed` и зафиксированным fallback. High-VRAM smoke также выбрал large напрямую
  (`free=3540 MiB`, `threshold=3000 MiB`, `fallback=false`). vLLM 0.30.0 не поддерживает GGUF loader;
  добавлены per-target output limits, llama.cpp Compose service и route в сохранённой chat-модели.
- **Vensim `:EXCEPT:` и arrays**: добавлены wildcard и multiple exceptions, слияние
  complementary subranges, dimension aliases, явные partial-array projections и
  element-specific stock derivatives. Частичные определения не заполняются фиктивными нулями.
  Одинаковые dimensions объединяются только если они не являются независимыми осями одной
  переменной. Исправлены mixed fixed/wildcard indices и multiword numeric indices.
- **Bounded Vensim macros**: expression/stock macros, локальные уравнения и вложенные вызовы
  разворачиваются до основного parser. Циклы, рекурсия, неверное число аргументов и чрезмерное
  расширение отклоняются; arbitrary code/include не появляются.
- **Внешняя совместимость**: SDXorg — **63 imported, 63 simulated, 62 matched** из 148
  reference-моделей при прежних `rtol=1e-3`, `atol=1e-5`; прежние совпадения сохранены.
  Для Rössler независимый Euler float32 дал 0 ошибок в 9603 stock-точках; float64 сохраняет
  52 точки возле нуля вне допуска. Это подтверждённая разница reference precision, а не
  основание менять основной solver или допуски.
- **Robustness**: добавлены 17 новых русских/английских и negative cases. PDE/Wiener noise
  отклоняются до LLM-запроса, обратный явный time interval проверяется, zero-equilibrium
  снова допускается без отмены запрета vacuous self-decay, явные shared ODE units имеют
  приоритет над физическими догадками LLM. Отчёт разделяет model и expected-error outcomes.
- **LLM compatibility**: generic `time unit(s)` нормализуется в `time`; строковые units
  компонентов и параметров проходят через существующий strict units parser (`"1/time"` →
  `{"time": -1}`), malformed типы по-прежнему отклоняются.
- **Controlled evaluation framework**: `benchmark.py --mode ablation` сравнивает direct,
  typed pipeline без repair и полный pipeline на одних `prompt_id/run` и одном LLM.
  Direct не использует ModelBrief, ComponentPlan, patterns, RAG или repair; все режимы
  сохраняют безопасный AST, validation, simulation и exports. Добавлены frozen protocol
  и corpus/pipeline/protocol hashes, LLM/seed metadata и protocol deviations. Повторы используют
  парные `base_seed + run_index`: seed совпадает между arms и моделями, но не дублируется между runs.
- **Paired statistics и expert review**: exact McNemar, prompt-cluster bootstrap CI,
  Holm correction, offline `evaluate.py compare|export|agreement`. Blind expert artifacts
  не раскрывают режим и служебные метаданные; private answer key отделён. Cohen's kappa
  рассчитывается до adjudication, no_model по умолчанию не завышает agreement.
  Реальный blind-прогон Ministral 8B выполнен; независимая экспертная разметка ещё не проводилась.
- **8B evaluation**: Qwen3-8B-Q4_K_M на RTX 5090, 70 cases, один pipeline
  `62695337cf3f49127909d0cb567fa98e95d37faf98c9df854ec169f851d37f91`.
  Acceptance2 — 70,83% по всем метрикам, acceptance3 — 79,17%, acceptance4 — 61,11%;
  composition — 100% executable/semantic и 75% behavior. Общий результат — 72,86%
  executable/semantic и 71,43% behavior, repair rate 82,86%, average 64,683 с.
  Targets 90/85/85 не достигнуты: malformed JSON, truncation и component errors сохраняются.
  Это не подтверждённая замена 30B. Пик мониторинга — 80 °C и 176,91 Вт;
  после остановки vLLM — 225 MiB. 14B, новые live robustness/long-context отложены;
  LoRA/fine-tuning не запускались.
- **OpenRouter 8B hardening**: baseline `qwen/qwen3-vl-8b-instruct` (Parasail bf16) на
  acceptance2–4 — 86,36% executable/semantic/behavior (19/22). Исправлены stock/parameter
  shadowing до schema validation, разбор явных ODE с финальной точкой и русскими запятыми,
  substring false positives в pattern selector, dimensional inference numeric literals,
  знакопеременный scheduled net inflow и cloud/variable collisions. Добавлены экспоненциальный
  retry для временных provider errors и отдельный infrastructure flag без исключения таких
  случаев из знаменателя. GPU, 14B и RAG в этих прогонах не используются.
- **8B provider comparison и composition**: Llama-3.1-8B (CoreWeave bf16) дала
  36,36% executable/semantic и 31,82% behavior, со schema — 59,09% и 54,55%.
  `mistralai/ministral-8b-2512` (официальный Mistral endpoint) на начальном acceptance2–4
  достигла 90,91% executable/semantic и 86,36% behavior. Component Schema включается opt-in;
  добавлены canonical time units, идентичные shared ODE parameters, conservative unit fallback,
  delay disconnected-terminal/vacuous-flow и duplicate-input validation, а также точная
  нормализация эквивалентных terminal adapters. Метрики разных моделей не смешиваются.
- **Pattern shortcut и numerical accuracy**: opt-in `LLM_PATTERN_SHORTCUT=1` использует
  validated archetype без LLM только для qualitative/default descriptions; пользовательские
  числа и конфликтующие временные/физические единицы отключают shortcut. Сложные SIRS/student
  patterns получают canonical flows/auxiliaries без потери пользовательских constants. Delay
  сохраняет third order через `delay_time/4`, а self-decay использует horizon-aware Euler step.
  Добавлены opt-in metadata, redundant-literal parameter cleanup и queue composition guidance.
  Inferred integration ограничен 10000 внутренних шагов на модель.
- **Frozen 8B regression**: pipeline `a5fc3038a94ea8860b80363e3f3e4d190b4bec339312d74d01f5af5d0a7bb8ff`.
  Acceptance2 — 100%, acceptance3 — 79,17%, acceptance4 — 100%; сводно 61/66 = 92,42%
  executable/semantic/behavior. Stress 28 и original 26 — 100% по всем метрикам.
  Acceptance3 явно отмечен как слабый набор, сводные targets 90/85/85 выполнены.
  Также исправлено ложное распознавание `часть` как `час` в time-unit guard.
- **Blind ablation на frozen Ministral 8B**: 24 prompts × 3 на pipeline
  `a5fc3038a94ea8860b80363e3f3e4d190b4bec339312d74d01f5af5d0a7bb8ff`.
  Direct — 2,78%; typed_no_repair — 95,83% executable и 90,28% semantic/behavior;
  full — 97,22% executable и 90,28% semantic/behavior. Full против direct: +94,44 п.п.
  executable и +87,5 п.п. semantic/behavior; full против typed_no_repair: +1,39 п.п.
  executable и 0 п.п. semantic/behavior, p=1,0. Экспортированы 216 annotation tasks и
  141 model artifact; независимая экспертная разметка ещё не проводилась.
- **Проверки**: полный offline suite — 318 core, 20 backend и 12 frontend tests,
  2/2 browser E2E; Ruff, Biome, TypeScript, lock-проверки и production frontend build проходят.

## 0.5.0 — 2026-11-06

- **Structural resilience**: второй brief repair больше не получает malformed response в качестве
  якоря; полностью совпадающие components удаляются идемпотентно, конфликтующие IDs по-прежнему
  отклоняются. Добавлены regressions на обе ситуации.
- **Локальная 30B acceptance (RTX 5090)**: acceptance2 — 95,83% executable/semantic/behavior,
  acceptance3 — 100% executable/semantic и 87,5% behavior, acceptance4 — 100% по всем метрикам.
  Пороги 90/85/85 выполнены. Отдельные локальные ошибки — derivative-topology mismatch и
  composition ambiguity с двумя luggage stocks, а не solver failures.
- **Vensim interoperability**: добавлены inline metadata, dimensions, indexed references,
  per-element constants/auxiliaries и numeric multidimensional arrays. Stock-free function models
  выполняются без dummy stocks. Исправлены unary power precedence, runtime naming, wildcard `dim!`
  expansion и reference timestamp rounding. SDXorg улучшился с 16/16/15 до **35/35 imported/simulated
  и 34 matched**; Rössler остаётся numerical compatibility case с 52 точками возле нуля.
  Macros, `:EXCEPT:` и element-specific stock derivatives явно не поддерживаются.
- **Проверки**: 231 core, 20 backend и 12 frontend tests, 2/2 browser E2E; Ruff, Biome,
  TypeScript, lock-проверки и production frontend build зелёные.
- **Lexical RAG prototype**: воспроизводимый `build_rag_corpus.py` собирает 24 проверенных
  development-примера без acceptance/blind IDs. TF-IDF retrieval работает без vector DB и
  embeddings, включается только через `LLM_RAG_ENABLED=1`, использует один полный ComponentPlan
  с ограничением контекста и сохраняет source IDs в `generation_log`. Validators и deterministic
  ODE builder обязательны; по умолчанию RAG выключен. Добавлены leakage, ranking, size-limit,
  opt-in и provenance tests.
- **RAG A/B**: acceptance4 не входит в retrieval corpus. No-RAG и lexical RAG достигли 100%
  executable/semantic/behavior/graph (18/18) на одном pipeline `0cb682efa5fb968064218d2c0203c3cd3bdc0705077f56261eb9d6668a18520e`.
  Качественного улучшения нет: average 8,469 с без RAG и 16,381 с с RAG; repair rate 11,11%
  против 16,67%. RAG использовался во всех 18 cases, пять уникальных источников, максимум
  1690 context chars. Оставлен opt-in, LoRA не начиналась. Полный offline suite — 224 core tests.

## 0.4.0 — 2026-11-05

Семантика explicit ODE и независимая проверка обобщения.

- **Explicit ODE builder**: для распознанных `dX/dt = …` уравнений безопасный AST parser
  сам отделяет только верхнеуровневые слагаемые и внешние коэффициенты, не раскрывая скобки.
  LLM больше не может потерять outer multiplier, заменить `/3` на `3` или добавить декоративные
  parameters при переписывании явной формулы. Named parameters сохраняются только при реальном
  использовании. Дополнительная numerical equivalence probe сравнивает исходный RHS и собранную
  derivative на четырёх наборах значений через AST evaluator без `eval`; это не символьное доказательство,
  а консервативная проверка поддерживаемых выражений.
- **Prompt и repair**: факторизованная сумма остаётся одним term, delay numeric fields не принимают
  symbolic ids, а duplicate mechanisms не склеиваются автоматически с угадыванием топологии.
- **Missing-state восстановление**: непустой ComponentPlan обязан содержать все explicit ODE stocks,
  а state IDs не могут маскироваться под parameters. Если stock, initial и общие units однозначно
  заданы, builder восстанавливает пропущенный state из исходного описания вместо возврата
  статической модели; неоднозначные случаи отклоняются.
- **Component composition**: duplicate delay consumption с тем же flow или эквивалентной time
  constant отклоняется и направляется в repair. Независимый outflow с другой скоростью разрешён,
  существующие idempotent delay adapters сохранены.
- **Time settings**: непериодические inferred `time_step`/`saveper` нормализуются в divisor
  горизонта и кратный saveper. Явно заданные пользователем значения не перезаписываются.
  PySD labels с engine rounding до пяти знаков восстанавливаются в каноническую сетку только
  при совпадении длины и ошибке ≤ 5,1e-6; строгая output-grid проверка сохраняется.
- **Behavior evaluation**: stock ID с ожидаемым именем как отдельным token внутри составного ID
  разрешается только при единственном совпадении, например `warm` → `energy_in_warm_reservoir`.
  Сопоставление и простое plural resolution не зависят от регистра (`mentor` → `Mentors`).
- **Проверки**: 218 core, 20 backend и 12 frontend tests, 2/2 browser E2E; Ruff, Biome,
  TypeScript, lock-проверки и production frontend build зелёные. Acceptance2 до deterministic builder дал 83,33% по всем метрикам;
  после него тот же regression corpus достиг 100% executable/semantic/behavior (24/24), average
  6,948 с. Первый unseen blind 12×3 до deterministic builder дал 100% executable/semantic и 94,44%
  behavior; его regression после builder — 100% по всем метрикам (36/36). Acceptance3 regression
  достиг 100% executable/semantic и 95,83% behavior после missing-stock и casefold fixes.
  Эти наборы после анализа используются как regression, а не как новый independent proof.
  Live-прогоны выполнены через OpenRouter 30B без GPU.
- **Новый independent acceptance4**: `out/benchmark-openrouter-acceptance4-6x3-v1-deterministic.json`
  с шестью ранее не использованными описаниями × 3 достиг 100% executable/semantic/behavior
  (18/18) и 100% graph consistency при repair rate 27,78%, average 7,402 с. Pipeline hash —
  `0f5d29668df9e9bc10deeac4b877fc93798ee9a57c32243543e08cdd95d00374`.
- **Composition и time-grid acceptance**: после conservative delay validation, missing-stock
  restoration и engine label normalization acceptance3 v6 и acceptance4 v5 достигли 100%
  executable/semantic/behavior/graph (24/24 и 18/18), pipeline `cff52f49177a0fa4a68470a8ac9eeadf8bd7c1b52c4c9604f32ab17c8b7a10ef`.
  Acceptance2 v6 достиг 95,83% по всем метрикам (23/24); единственный malformed brief
  (массив вместо ModelBrief) был отклонён после bounded repair. Продуктовый E2E — 2/2.

## 0.3.0 — 2026-11-05

Typed component generation и независимая проверка обобщения.

- **Typed mechanisms**: для новых моделей вне pattern library добавлены `first_order`,
  `conditional_inflow`, `queue`, `scheduled_flow`, `delay` и `polynomial_ode`. Короткий
  ModelBrief отделён от ComponentPlan; валидный plan заменяет свободные variables/equations
  детерминированным builder, а пустой plan сохраняет прежний pipeline. Известные archetypes
  и редактирование base model не переключены на новый путь.
- **LLM compatibility**: component stage использует JSON-only decoding после подтверждённых
  ошибок guided decoding на 30B, но сохраняет Pydantic validation и bounded repair. Добавлены
  однозначная нормализация descriptive ids, first-order parameters и безопасный разбор
  unquoted numeric arithmetic через DSL без `eval`.
- **Topology и units**: повторные stocks каскада объединяются только при совпадающих
  initial/units/derivative/bounds; cloud не требует фиктивные units. Coefficient units
  выводятся из stock/time − expression units; SI и compound unit names нормализуются.
  Неиспользуемые ODE parameters запрещены. Additive ODE literals получают units соседних
  слагаемых без изменения формулы. `divide(a,b)` нормализуется в `div`.
- **Численная устойчивость**: isolated derivative становится эквивалентным net-flow;
  несогласованная derivative сохраняется и отклоняется. Очередь ограничивает service без
  скрытого clamp stock. Delay имеет явный initial rate; узкий delay/first_order adapter
  устраняет дублирование consumption только при совпадающей topology. При длинном горизонте
  увеличивается только SAVEPER, а TIME STEP сохраняется.
- **Behavior evaluation**: добавлены analytic exponential, monotonic, cascade, sign changes,
  delayed response, event change, steady state, range и conservation oracles. Independent
  corpus содержит 14 предметных областей, новый confirmation corpus — ещё 10 описаний вне
  pattern library. Исправлены ошибки самих oracles для equilibrium queue, finite burst и
  distributed delay; one-stock resolution не зависит от произвольного имени переменной.
- **Independent OpenRouter 14×3 v6**: 90,476% executable, semantic и behavior (38/42),
  graph consistency среди принятых 100%, repair rate 26,19%, average duration 8,811 с.
  Targets 90/85/85% достигнуты на этом development-independent corpus. Более ранний v5
  имел 38,1%/31,0%; targeted hardening не подменяет полный benchmark. FitzHugh в v6 остался
  0/3, transport 2/3, поэтому универсальная стабильность не заявляется.
- **Independent confirmation 10×3**: после исправления idempotent delay consumption,
  brief repair и conservative stock-name resolution итоговый v3 достиг 96,67%
  executable/semantic (29/30) и 90% behavior (27/30), repair rate 16,67%, average 7,751 с.
  Targets пройдены и на новом corpus. Nonlinear recovery имеет 2/3 executable и 1/3 behavior,
  two-stage heating — 2/3 behavior; validators и behavior-oracles не ослаблялись.
- **Внешняя совместимость**: новый `external_benchmark.py` проверяет внешние модели без LLM.
  Исправлены Vensim blank comments и `.Control` parsing, reference blank cells и исходный
  SAVEPER. SDXorg/test-models commit `21aab02739dc5187bc9564e4d3de14e575905d2f`:
  154 Vensim-файла, 148 с эталоном, 16 импортированы и симулированы, 15 совпали численно.
  Это отдельная interoperability-метрика, а не text-to-model dataset или LLM quality.
- **Продуктовая интеграция**: brief schema больше не отправляет provider неиспользуемые
  `$defs` component-моделей после удаления соответствующих полей; это устраняет HTTP 400
  OpenRouter на первой стадии генерации. Добавлены русские подписи `components`, `equations`
  и `smoke`, а браузерный тест не зависит от языка произвольного названия модели.
- **Проверки и границы**: 200 core, 20 backend и 12 frontend tests, 2/2 browser E2E;
  отдельный live-сценарий ceramics подтвердил сохранение typed `first_order`, LaTeX и симуляцию.
  Ruff, Biome, TypeScript, lock-проверки и production frontend build зелёные. Live-итерации выполнены только через
  OpenRouter `qwen/qwen3-30b-a3b-instruct-2507`, GPU не использовался. RAG/LoRA не начинались;
  production deployment по-прежнему не выполнялся.

## 0.2.2 — 2026-11-04

Устойчивость генерации и воспроизводимая оценка на расширенных corpus.

- **Structured generation**: non-null initial обязателен не только у stock, но и у constant;
  нулевые значения сохраняются; stock определяется также по flow endpoints, а значения
  constants сохраняются между стадиями.
  Пустой assumption.value восстанавливается только из явно заданного значения переменной.
- **Нормализация и форматы**: поддержаны wrapper calls, bracketed arguments, JSON-string AST,
  числовые shorthand `lit`, `DELAY1I/DELAY3I/SMOOTHI/SMOOTH3I` и Vensim boolean `MIN/MAX`.
  Исправлены соответствующие Vensim/XMILE round-trips и time defaults при repair.
- **Проверка качества**: smoke проходит полный горизонт, статические supply-delay модели
  отклоняются; units, topology и semantic validators не ослаблены. Bass diffusion требует
  potential adopters и word-of-mouth, а не только согласованные units.
- **Archetype selection**: добавлены предметные признаки естественных описаний; все 58
  описаний в исходном, validation и confirmation corpus выбирают ожидаемый archetype.
  Pattern передаёт initial, units, time и проверенные уравнения в коротком DSL на generation
  и repair-стадиях, вместо громоздкого AST и неявного угадывания коэффициентов.
- **Воспроизводимость benchmark**: сохраняются prompt и успешные raw LLM responses до parsing;
  прежние JSON-стадии повторяемого case очищаются. Отчёт содержит provider/model,
  structured-output settings, max repairs, concurrency, SHA-256 corpus и pipeline.
- **Пропускная способность**: опциональный `--concurrency` ограничивает одновременные запросы
  без изменения порядка результатов. Значение по умолчанию — 1 для локального inference.
- **Structural repair**: пропущенные variables сохраняются; при units-only ошибках
  kinds и topology не меняются, а при topology-ошибках можно восстановить constant.
  Undeclared ids отклоняются на equations-стадии, не доходя до полного repair.
- **Provider resilience**: network errors, HTTP 408/409/425/429 и 5xx получают ограниченные
  exponential-backoff retries; клиентские schema errors не повторяются автоматически.
  Пустой LLM content возвращает диагностику с finish_reason вместо непонятного KeyError.
- **Диагностика и артефакты**: units errors содержат операцию и размерности операндов;
  однозначные shorthand assumption paths сохраняют явно заданные initial/expression.
  Каждый завершённый benchmark-case отдельно сохраняет `case.json` до общего отчёта.
- **Domain hardening**: Bass отклоняет незапрошенный monetary budget на variables-стадии;
  equilibrium по умолчанию не подставляется в dynamic archetypes. Добавлены DSL aliases
  `Time` и `IF THEN ELSE(...)`, точные units diagnostics и проверенные supply/bullwhip repairs.
- **Canonical normalized patterns**: новые Lorenz/VDP/Duffing без explicit physical
  parameters используют equations из validated pattern вместо повторного LLM-вывода;
  initial/constants сохраняются, archetype-provenance явный. Это устраняет потерю
  размерных коэффициентов и выдуманные physical ids. Targeted oscillators v16 — 3/3.
- **Проверки**: 143 core tests, 20 backend tests, 12 frontend tests, 2/2 browser E2E,
  Ruff, Biome, TypeScript, lock-проверки и production frontend build зелёные. Полный v9:
  83,3%/83,3%/79,2%; v11: 85,4%/85,4%/83,3%; confirmation v12: 81,25% по всем метрикам —
  targets не достигнуты на тех baselines. Исходный OpenRouter 26×3: 94,87% по всем
  метрикам; confirmation v16: 95,83% executable, 95,83% semantic, 93,75% behavior —
  targets превышены. Validation v13: 100% по всем метрикам. Targeted SIR v14 — 1/1 без
  repairs; targeted Lorenz после разрешения subset exogenous inputs — 1/1 без repairs.
  Прогоны выполнены на OpenRouter 30B без GPU и затем подтверждены на локальной 30B.
- **Local acceptance**: `QuantTrio/Qwen3-VL-30B-A3B-Instruct-AWQ` на RTX 5090, concurrency=1,
  pipeline `fd76128a730941bac144ddb0d0fb987ae710bf7a93c4fa63ebdcd59ae3637017`.
  Исходный 26×3: 98,7% по всем метрикам, average 16,49 с; held-out 16×3:
  97,9% executable/semantic и 95,8% behavior, average 17,831 с. Температура под нагрузкой
  не превысила 74°C, после завершения GPU простаивает.
- **Остаточные ограничения**: отдельные LLM-ответы используют unsupported `divide`;
  корректное статическое равновесие не засчитывается как dynamic behavior. Эти случаи не
  скрыты и не привели к ослаблению validators; обязательные пороги всё равно превышены.

## 0.2.1 — 2026-11-03

Устойчивость repair и проверенный локальный inference на RTX 5090.

- **Repair**: неудачные ответы repair расходуют ограниченный бюджет вместо немедленного
  прерывания; прежние уравнения сохраняются при `null`; число попыток записывается
  и для failed benchmark cases.
- **Structured output**: kind-specific schema требует ненулевой `initial` у stock и
  запрещает `null` на уровне guided output, а не только последующей валидации.
- **Нормализация**: нулевые literals получают явные units через умножение на ноль,
  числовые формулы сворачиваются в literals, `dimensionless` приравнен к `{}`, stock
  derivative удаляется при заданной flow topology, динамические constants становятся
  auxiliaries. Импортированные модели эта generation-нормализация не изменяет.
- **Численная проверка**: smoke-симуляция выполняется на полном горизонте и входит
  в bounded repair; нестабильная модель не возвращается как готовая.
- **Локальный inference**: на RTX 5090 Laptop 24 GB под WSL2 подтверждены vLLM,
  CLI generate/simulate, REST generation/simulation и полный продуктовый сценарий
  OTP → модель → контекстный вопрос → новая версия → симуляция → Python export.
  Измеренные smoke-прогоны: predator-prey 22,6 с без repairs и teacup 14,1 с без repairs;
  около 21 ГБ VRAM и обычно 130–150 токенов/с.
- **Pattern selection**: специфичность тегов учитывается при выборе archetype;
  отдельный golden test подтверждает правильный выбор для всех 26 benchmark-описаний.
- **Полный local benchmark**: 26 описаний × 3 запуска (78 cases) на RTX 5090:
  executable 83,3%, semantic 83,3%, behavior 75,6%, средняя длительность case 31,256 с.
  Bullwhip прошёл 3/3, студенческий клуб 2/3; все 26 описаний имеют хотя бы один
  semantic success, 14 описаний имеют behavior success во всех трёх запусках.
  Целевые 90/85/85% не достигнуты; validators не ослаблены ради pass-rate.
- **Запуск**: ожидание первой загрузки весов настраивается через
  `VLLM_HEALTH_START_PERIOD`, по умолчанию 1800 секунд.

Проверки: generation_core 104 tests, backend 20 tests, frontend 12 tests и 2/2
детерминированных браузерных E2E; Ruff, TypeScript и production builds зелёные.
Production quality gate и production release не выполнены.

## 0.2.0 — 2026-11-03

Устойчивость LLM-генерации, behavior benchmark и локальный inference-контур.

- **DSL и нормализация**: LLM может возвращать короткие формулы, числа и
  AST-подобные строки; безопасный parser без `eval` преобразует их в canonical AST.
  Нормализуются function-call shorthands, `initial → expression` и numeric assumptions.
- **Structured output**: strict JSON Schema для brief, variables, equations, chat и
  repair. Несовместимость provider больше не скрывается автоматическим fallback;
  unstructured fallback доступен только через явный opt-in.
- **Repair**: общий bounded budget охватывает ранние стадии и финальную валидацию;
  добавлены проверки unknown references на variables-стадии, точные ошибки,
  сохранение repair-ответов и smoke-симуляция готовой модели.
- **Semantic и behavior checks**: SIRS проверяет infection, immunity loss,
  сезонный contact rate и возможность роста эпидемии. Benchmark выполняет полный
  горизонт и проверяет finite values, repeated waves, bullwhip, campaign wave,
  sign changes, limit cycle и two-well switching.
- **Pattern library**: 16 validated archetypes, включая SIRS, supply chain bullwhip,
  студенческий клуб, Лоренца, Ван дер Поля и Даффинга. Benchmark corpus расширен
  с 20 до 26 описаний.
- **Локальные LLM**: OpenAI-compatible provider `local`/`vllm` без обязательного
  API key и без облачного fallback. Добавлен optional Docker Compose override
  для 30B-A3B AWQ на NVIDIA GPU с контекстом 16K.
- **Документация**: обновлены PRD, корневой и модульные README, env examples и
  инструкции локального запуска.

Проверки: generation_core 96 tests, backend 20 tests, frontend 12 tests и 2/2
браузерных E2E; Ruff и production build зелёные. Все шесть behavior-oracles,
fixture CLI/benchmark и live OpenRouter predator-prey — 0 repairs, 41 simulation point,
все значения конечные. Live SIRS с остаточным `R₀ < 1` после bounded repairs был
корректно отклонён, а не выдан как готовая модель. Полный benchmark 26×3 и реальный
30B-инференс в текущем окружении не выполнялись.

## 0.1.0 — 2026-11-03

Первая модульная версия sdCloud: независимый движок генерации, продуктовый
backend и браузерное рабочее пространство вместо прежней монолитной реализации.

- **generation_core**: canonical `ModelDocument`, типизированные AST уравнений,
  stocks/flows/auxiliaries/constants, проверка units и топологии, CLD/SFD,
  библиотека системно-динамических шаблонов и ограниченный LLM repair.
- **Симуляции и анализ**: PySD/SciPy, методы Euler/RK4/RK45/DOP853/LSODA/BDF,
  lookup-таблицы, условия и события, задержки, сценарии, sensitivity analysis,
  calibration, импорт Vensim/XMILE и экспорт Python/Vensim/XMILE.
- **Интерфейсы движка**: CLI и REST API, PostgreSQL/Alembic, Taskiq + Redis,
  изолированные рабочие директории, идемпотентные задачи, watchdog и health checks.
- **Backend**: регистрация и вход по email/OTP без гостевого доступа,
  access/refresh-сессии, приватные беседы, модели, версии, симуляции и exports;
  обращение к generation_core только по HTTP.
- **Контекстный чат**: ответы и уточнения без создания модели, редактирование
  текущей модели через `base_model`, неизменяемые версии и корректный порядок
  сообщений при одинаковых timestamps.
- **Frontend**: Next.js + FSD, лендинг и кабинет, список бесед и моделей,
  просмотр CLD/SFD, запуск симуляций, интерактивные графики и экспорт CSV;
  форматирование уравнений через KaTeX.
- **Инфраструктура**: Docker Compose для всех сервисов, примеры конфигурации,
  `.gitignore`/`.dockerignore`, исключающие секреты, зависимости, кэши,
  рабочие директории и результаты локальных прогонов.
- **Документация**: корневой README с архитектурой и запуском всего стека;
  отдельные README для generation_core, backend и frontend с конфигурацией,
  CLI/API, командами разработки и проверками.

Проверки: unit/integration-тесты модулей и браузерные E2E-сценарии;
дополнительно через live OpenRouter построены и численно проверены модели
Лоренца, Ван дер Поля и Даффинга. Полный benchmark 20×3, production release
и провайдер локальных LLM ещё не выполнены.
