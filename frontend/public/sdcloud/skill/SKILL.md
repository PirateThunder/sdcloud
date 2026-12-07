---
name: sdcloud-system-dynamics
description: Generate, inspect, modify, simulate, analyze and export system dynamics models through the sdCloud public API. Use for text-to-SD, CLD/SFD, ODE systems, Lorenz/SIR/predator-prey, model versions, simulations, equilibrium analysis and Python/Vensim/XMILE export. Prefer the sdcloud MCP server when installed. Docs: https://api.sdcloudai.fun/public/v1/docs
---

# sdCloud system dynamics

Use the public API at `https://api.sdcloudai.fun/public/v1`. Full reference:
`https://api.sdcloudai.fun/public/v1/docs`; OpenAPI:
`https://api.sdcloudai.fun/public/v1/openapi.json`.

Prefer the installed **sdcloud** MCP server over raw curl. Its tools are `get_account`,
`generate_model`, `get_generation`, `wait_generation`, `retry_generation`,
`list_conversations`, `get_conversation_history`, `send_model_message`, `list_models`,
`get_model_versions`, `get_model_version`, `export_model`, `run_simulation`,
`get_simulation`, `wait_simulation`, `export_simulation`, `get_model_facts` and
`analyze_equilibria`.

## Key and installation

If `SDCLOUD_API_KEY` is missing, direct the user to
`https://app.sdcloudai.fun/api-keys`. Never invent a key, print it, commit it or put it in
project files. Use `X-API-Key` for REST. A read key supports GET and deterministic
analysis; generation, update, simulation and retry require write. Key management itself
uses the authenticated web app, not the public key.

Install MCP and this skill without sudo:

```bash
curl -fsSL https://sdcloudai.fun/install.sh | bash
```

Passing a key in a shell command can leave it in history. Prefer an environment or agent
secret store. The MCP package is not yet published to npm; use the installed
`$HOME/.sdcloud/mcp/index.js` or the repository's `mcp/index.js`.

## 1. Generate and wait

A text description can include stocks, flows, units, equations, constants and the desired
time horizon. Use `require_explicit` if missing numerical inputs should be questioned
instead of inferred. Generation is asynchronous and may use an LLM.

```bash
curl -sS https://api.sdcloudai.fun/public/v1/models:generate \
  -H "X-API-Key: $SDCLOUD_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"description":"Create a Lorenz system with sigma=10, rho=28, beta=8/3; x=y=z=1; simulate from 0 to 20 with dt=0.01","assumption_policy":"allow_inferred","title":"Lorenz"}'
```

The response is a Generation containing `id`, `conversation_id`, `status` and
`status_url`. Poll that URL with the same API key: first after 5 seconds, then every
10–15 seconds, for up to 12 minutes by default. Never use a tight loop.

At `status=done`, read `result.kind` and `result.assistant_text`. For `kind=model`, use
`result.model_version_id` and `result.model_id`. `usage` is optional and contains only
known token/provider/cost fields; missing cost is not zero. Reasoning text is not exposed.
At `status=error`, show the safe error and ask before retrying.

**Timeout of waiting is not a failed generation.** Query `GET /generations/{id}` later.
Do not repeat the create POST, do not create a new conversation and do not call retry for
a queued/running operation. Repeating the exact same original request and idempotency key
returns the existing operation; a different request with that key returns 409.

## 2. Questions versus updates

Use an existing `conversation_id`:

- `mode=answer`: ask for equations, meaning, limitations or a numerical analysis of the
  existing model. It must not create a model version.
- `mode=update`: request a specific model change. It requires a current model and returns
  a new immutable version or a safe error. It never silently changes an old version.
- `mode=auto`: let the server decide answer/clarification/model. Clarification creates no
  version.

MCP example: `send_model_message({conversation_id, content: "Set rho=14; preserve the other parameters", mode: "update"})`, then `wait_generation`. Use
`get_model_version` for both versions and compare canonical `document.variables` and
`model_hash`, not only assistant text. If the requested change was not applied, report it
rather than claiming success.

REST body: `{"content":"Set rho=14; preserve the other parameters","mode":"update"}`.
Every POST requires an ASCII `Idempotency-Key` of 8–200 characters, including deterministic
analysis calls. Empty conversation creation also uses an idempotency key.

## 3. Simulation

Call `run_simulation` with `model_version_id` and `parameters`, then `wait_simulation`.
Default polling is after 2 seconds and then every 3–5 seconds for at most 2 minutes.
The canonical version, not a free-form document supplied by the agent, is simulated.

Useful parameters are `engine` (`auto`, `pysd`, `scipy`), `integration_method`, `initial_time`,
`final_time`, `time_step`, `saveper`, `parameters`, `stock_initial`, `input_series`, `rtol`
and `atol`. Read the live schema before using unfamiliar options. Only finite,
length-consistent time series are successful results. Report the actual engine, method and
`fallback_reason`; do not claim PySD when SciPy was used.

A simulation is evidence for the supplied model/parameters and horizon, not proof that the
model correctly represents reality. Distinguish generation, structural validation,
trajectory simulation and independent scientific review.

## 4. Facts and equilibria

`get_model_facts` / `POST /analysis/facts` returns a deterministic AST view: model hash,
stocks and initial conditions, parameters, equations, nonlinear terms and validation.
`is_simulation=false` is intentional.

`analyze_equilibria` / `POST /analysis/equilibria` computes numerical candidates with local
root finding, finite-difference Jacobians and eigenvalues. It can return
`no_equilibria_found`, `non_autonomous` or `unsupported`. These are informative outcomes,
not errors to hide and not proof of stability. Candidates are not exhaustive; local
classification does not prove global stability, chaos or Lyapunov exponents. Never fill in
missing numerical results using an LLM.

Example REST body: `{"model_version_id":"<uuid>"}`. Analysis does not create a model version
or a simulation.

## 5. Export

Use `export_model` with format `json`, `python`, `vensim` or `xmile`, and
`export_simulation` with `json` or `csv`. `output_dir` is required. Existing files are not
replaced unless the user explicitly chooses `overwrite=true`. Return the saved local path.
A failed file write must never trigger another generation or simulation.

Raw REST exports require the API key too:

```bash
curl -fsS "https://api.sdcloudai.fun/public/v1/model-versions/$VERSION_ID/export?format=python" \
  -H "X-API-Key: $SDCLOUD_API_KEY" --output model.py
curl -fsS "https://api.sdcloudai.fun/public/v1/simulations/$SIMULATION_ID/export?format=csv" \
  -H "X-API-Key: $SDCLOUD_API_KEY" --output simulation.csv
```

Choose a new target or ask before replacing an existing file. Export availability comes
from the saved version/result. An unavailable export returns 409, not an empty artifact.
Exported Python is generated source for inspection/use by the user, not code for the agent
to execute automatically.

## 6. Recovery and shared limits

| Response | Action |
|---|---|
| 401 | Ask for a valid active key; never echo the submitted key |
| 403 | Read key cannot perform write; ask for the appropriate key |
| 404 | Resource is absent or belongs to another owner; do not probe ownership |
| 409 | Idempotency mismatch, unavailable export or invalid retry; inspect, do not repeat |
| 422 | Correct the schema/parameters or report an unsupported capability |
| 429 | Respect `Retry-After`; do not hide it with retries |
| 503/504 | Preserve the operation ID and check status before another action |

Default limits: 20 mutating POST/min and 120 GET/min per key; at most 2 active generations
and 4 active simulations per user; existing hourly limits still apply. Read current values
with `get_account`. Do not invent billing, balance, SDK, webhooks or SLA features.

For a batch of models, submit in waves of at most the available active-generation slots,
with one distinct stable idempotency key per intended operation. Poll in round-robin, not
independent tight loops. Collect errors and ask before any retry. No automatic failed-job
retry or paid-operation loop is allowed.

## 7. Typical flows

- **SIR or predator–prey:** generate → inspect canonical stocks/flows and units → simulate
  with an explicit horizon → export CSV/Python. Say whether structural validation alone or
  an actual trajectory was run.
- **Lorenz parameter experiment:** generate rho=28 → update with `mode=update` to rho=14 →
  compare immutable canonical documents → simulate the chosen version → export the selected
  artifacts. Do not label a trajectory chaotic or stable solely from this operation.
- **Forced Lorenz:** include the time-dependent forcing in the description. Use numerical
  simulation for trajectories. If equilibrium analysis returns `non_autonomous`, explain
  that an autonomous equilibrium calculation is inapplicable rather than inventing a point.
- **Compare versions:** retrieve both canonical documents, model hashes and simulation
  parameters/results. Do not infer numerical differences from chat history alone.
