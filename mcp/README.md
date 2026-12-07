# sdCloud MCP

Node.js 20+ MCP server for the sdCloud public API. It provides system dynamics model generation, immutable versions, questions, updates, numerical simulation, verified analysis and authenticated file exports.

The server uses stdio and the official `@modelcontextprotocol/sdk`. It is a thin client of `/public/v1`: no direct access to `generation_core`, no hidden telemetry and no local LLM credentials.

## Install

From the repository:

```bash
cd mcp
npm ci --omit=dev --ignore-scripts
```

Or use the installer, which downloads the lockfile and installs into `$HOME/.sdcloud/mcp`:

```bash
curl -fsSL https://sdcloudai.fun/install.sh | bash
```

Create a key at **https://app.sdcloudai.fun/api-keys**. Use `read` for inspection and analysis; `read + write` is required for generation, updates, simulations and retries. The full key is shown once.

Set `SDCLOUD_API_KEY` through the agent's secret store or environment. Do not put it in source control or print it. Supplying a secret directly in a shell command can leave it in shell history; prefer the environment or a secret store. `SDCLOUD_API_URL` defaults to `https://api.sdcloudai.fun` and can point to a local backend for integration tests.

Claude Code, after installation:

```bash
claude mcp add sdcloud --scope user \
  --env SDCLOUD_API_KEY=your-key \
  -- node "$HOME/.sdcloud/mcp/index.js"
```

Generic MCP configuration:

```json
{
  "mcpServers": {
    "sdcloud": {
      "command": "node",
      "args": ["/absolute/path/to/.sdcloud/mcp/index.js"],
      "env": { "SDCLOUD_API_KEY": "your-api-key" }
    }
  }
}
```

For development from this directory, replace the argument with the absolute path to `mcp/index.js`, or use `npm start` through an appropriate wrapper. The package name is `@sdcloudai/mcp`, binary `sdcloud-mcp`; **it is not currently published to npm**, so do not rely on `npx @sdcloudai/mcp` yet.

## Healthcheck

```bash
SDCLOUD_API_KEY=... npm run healthcheck
# or: node index.js --healthcheck
```

This calls `GET /me` and the public `GET /openapi.json`; it creates no generation and spends no LLM budget. stdout carries MCP protocol messages when running as a server, so diagnostics go only to stderr. A missing key exits with a link to the key page and clean stdout.

## Tools

| Tool | Purpose |
|---|---|
| `get_account` | Owner, scopes and actual limits |
| `generate_model` | Create a conversation and asynchronous model generation |
| `get_generation` | Current status, result, canonical links and known usage |
| `wait_generation` | Poll after 5s, then every 12s; default maximum 12min |
| `retry_generation` | Retry a failed Generation only after explicit user confirmation |
| `list_conversations` | Paginated conversations |
| `get_conversation_history` | Ordered messages and resource links |
| `send_model_message` | `auto`, `answer` or `update` in an existing conversation |
| `list_models` | Owned models and latest version IDs |
| `get_model_versions` | Immutable versions of a model |
| `get_model_version` | Full canonical ModelDocument and validation |
| `export_model` | JSON, Python, Vensim or XMILE to an explicit directory |
| `run_simulation` | Start a numerical simulation for an immutable version |
| `get_simulation` | Status, engine/method, warnings and finite time series |
| `wait_simulation` | Poll after 2s, then every 4s; default maximum 2min |
| `export_simulation` | JSON or CSV to an explicit directory |
| `get_model_facts` | Deterministic AST stocks, equations, units and nonlinear terms |
| `analyze_equilibria` | Numerical candidate equilibria and local classification |

`run_simulation.parameters` uses the REST names: `engine`, `integration_method`, `initial_time`, `final_time`, `time_step`, `saveper`, `parameters`, `stock_initial`, `input_series`, `rtol`, `atol`. Consult the live [OpenAPI reference](https://api.sdcloudai.fun/public/v1/docs) for the complete schema.

## Operating rules

1. `generate_model` returns a Generation, not a finished model. Call `wait_generation`, then follow `result.model_version_id`.
2. Use `send_model_message` with `mode=answer` for questions. No new version is created.
3. Use `mode=update` for a requested change. Verify the resulting canonical document and version number instead of trusting only assistant text.
4. A wait timeout returns the last resource with `wait_status=timeout`. It is not a model failure. Query status later; never blindly repeat POST or call retry for a queued/running job.
5. Every POST gets a new UUID `Idempotency-Key` for a new tool invocation. Network or server errors are not automatically retried. Do not issue a second user operation just because a wait timed out.
6. MCP respects API error codes and surfaces `retry_after_seconds`. It does not hide rate limits in a tight retry loop.
7. `output_dir` is mandatory for exports. A fixed safe filename is chosen by format. The write is atomic and mode `0600`; existing files fail unless `overwrite=true`.
8. SIGINT/SIGTERM stop local waiting. They do not cancel the server job and do not create a replacement job. Find existing work via IDs/list endpoints before trying again.
9. Usage is returned only if known. Missing cost is not zero cost. Reasoning text is not collected or returned.
10. Facts are not a simulation. Candidate equilibria are not exhaustive; local eigenvalues do not prove global stability, chaos or scientific validity.

## Development

```bash
npm ci --ignore-scripts
npm test
```

Tests use the SDK's real in-memory MCP transport, `tools/list`, tool calls and mock REST. They verify idempotency headers, error envelopes, timeout behavior, export overwrite protection and missing-key stdout/stderr separation. No real LLM or production operation is used.
