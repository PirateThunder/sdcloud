#!/usr/bin/env node

import { randomUUID } from 'node:crypto'
import { realpathSync } from 'node:fs'
import { link, mkdir, readFile, rename, unlink, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js'
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js'
import { z } from 'zod'

const PACKAGE = JSON.parse(
  await readFile(resolve(dirname(fileURLToPath(import.meta.url)), 'package.json'), 'utf8'),
)
const DEFAULT_API_URL = 'https://api.sdcloudai.fun'
const KEY_URL = 'https://app.sdcloudai.fun/api-keys'
const UUID = z.string().uuid()
const PAGE = {
  limit: z.number().int().min(1).max(100).default(20),
  offset: z.number().int().min(0).default(0),
}
const WAIT = {
  timeout_seconds: z.number().min(0.1).max(7200).default(720),
}
const delay = (ms, signal) =>
  new Promise((resolveDelay, reject) => {
    if (signal?.aborted) {
      reject(new Error('Waiting cancelled; the server operation was not cancelled'))
      return
    }
    const onAbort = () => {
      clearTimeout(timer)
      reject(new Error('Waiting cancelled; the server operation was not cancelled'))
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort)
      resolveDelay()
    }, ms)
    signal?.addEventListener('abort', onAbort, { once: true })
  })

export class SdcloudApiError extends Error {
  constructor(status, code, message, retryable = false, retryAfter = null) {
    super(message)
    this.status = status
    this.code = code
    this.retryable = retryable
    this.retryAfter = retryAfter
  }
}

export class SdcloudClient {
  constructor({
    apiKey = process.env.SDCLOUD_API_KEY,
    baseUrl = process.env.SDCLOUD_API_URL,
    fetchImpl = fetch,
  } = {}) {
    if (!apiKey) {
      throw new Error(`SDCLOUD_API_KEY is required. Create a key at ${KEY_URL}`)
    }
    this.apiKey = apiKey
    this.baseUrl = (baseUrl || DEFAULT_API_URL).replace(/\/+$/, '')
    const parsed = new URL(this.baseUrl)
    if (!['http:', 'https:'].includes(parsed.protocol) || parsed.username || parsed.password) {
      throw new Error('SDCLOUD_API_URL must be an HTTP(S) origin without credentials')
    }
    this.fetch = fetchImpl
  }

  url(path) {
    if (!path.startsWith('/') || path.includes('..') || path.includes('//')) {
      throw new Error('Invalid API path')
    }
    return new URL(
      path === '/openapi.json' ? `/public/v1${path}` : `/public/v1${path}`,
      `${this.baseUrl}/`,
    )
  }

  async fetchResponse(
    path,
    { method = 'GET', body, idempotencyKey, signal, authenticated = true } = {},
  ) {
    const headers = {
      Accept: 'application/json',
      'User-Agent': `sdcloud-mcp/${PACKAGE.version}`,
      'X-SdCloud-Client': 'mcp',
    }
    if (authenticated) headers['X-API-Key'] = this.apiKey
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    if (method === 'POST') headers['Idempotency-Key'] = idempotencyKey || randomUUID()
    const timeout = AbortSignal.timeout(60_000)
    try {
      return await this.fetch(this.url(path), {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
        redirect: 'error',
      })
    } catch {
      if (signal?.aborted) throw new Error('Request cancelled; check status before any retry')
      throw new SdcloudApiError(0, 'network_error', 'Cannot reach the sdCloud API', true)
    }
  }

  async request(path, options = {}) {
    const response = await this.fetchResponse(path, options)
    let data
    try {
      data = await response.json()
    } catch {
      throw new SdcloudApiError(
        response.status,
        'invalid_response',
        'API returned malformed JSON',
        true,
      )
    }
    response.parsedBody = data
    if (!response.ok) throw apiError(response)
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      throw new SdcloudApiError(
        response.status,
        'invalid_response',
        'API returned an unexpected value',
      )
    }
    return data
  }

  get(path, { query, signal, authenticated = true } = {}) {
    let suffix = path
    if (query) {
      const params = new URLSearchParams()
      for (const [key, value] of Object.entries(query)) {
        if (value !== undefined) params.set(key, String(value))
      }
      const queryString = params.toString()
      if (queryString) suffix += `?${queryString}`
    }
    return this.request(suffix, { signal, authenticated })
  }

  post(path, body, { signal, idempotencyKey } = {}) {
    return this.request(path, { method: 'POST', body, signal, idempotencyKey })
  }

  async download(path, format, { signal } = {}) {
    const response = await this.fetchResponse(`${path}?format=${format}`, { signal })
    if (!response.ok) {
      try {
        response.parsedBody = await response.json()
      } catch {
        response.parsedBody = null
      }
      throw apiError(response)
    }
    const size = Number(response.headers.get('content-length') || 0)
    if (size > 64 * 1024 * 1024) {
      throw new Error('Export exceeds the 64 MiB MCP safety limit')
    }
    const content = await response.arrayBuffer()
    if (content.byteLength > 64 * 1024 * 1024) {
      throw new Error('Export exceeds the 64 MiB MCP safety limit')
    }
    return new TextDecoder('utf-8', { fatal: true }).decode(content)
  }
}

function apiError(response) {
  const data = response.parsedBody
  const error = data?.error
  const retryAfter = Number.parseInt(response.headers.get('retry-after') || '', 10)
  return new SdcloudApiError(
    response.status,
    typeof error?.code === 'string' ? error.code : 'http_error',
    typeof error?.message === 'string'
      ? error.message.slice(0, 1000)
      : `API returned HTTP ${response.status}`,
    error?.retryable === true,
    Number.isFinite(retryAfter) ? retryAfter : null,
  )
}

export async function waitForResource(
  getResource,
  {
    timeoutSeconds,
    firstDelaySeconds,
    intervalSeconds,
    signal,
    onProgress,
    sleep = delay,
    now = () => Date.now(),
  },
) {
  const deadline = now() + timeoutSeconds * 1000
  let latest = null
  let attempt = 0
  while (true) {
    const remaining = deadline - now()
    if (remaining <= 0) {
      latest ||= await getResource(signal)
      return { ...latest, wait_status: 'timeout' }
    }
    const pause = Math.min(attempt === 0 ? firstDelaySeconds : intervalSeconds, remaining / 1000)
    await sleep(pause * 1000, signal)
    latest = await getResource(signal)
    attempt += 1
    await onProgress?.(latest, attempt)
    if (latest.status === 'done') return { ...latest, wait_status: 'completed' }
    if (latest.status === 'error') return { ...latest, wait_status: 'failed' }
    if (now() >= deadline) return { ...latest, wait_status: 'timeout' }
  }
}

const EXPORT_FILES = {
  model: { json: 'model.json', python: 'model.py', vensim: 'model.mdl', xmile: 'model.xmile' },
  simulation: { json: 'simulation.json', csv: 'simulation.csv' },
}

export async function exportArtifact(client, kind, id, format, outputDirectory, overwrite, signal) {
  const filename = EXPORT_FILES[kind]?.[format]
  if (!filename) throw new Error('Unsupported export format')
  const directory = resolve(outputDirectory)
  const target = resolve(directory, filename)
  if (dirname(target) !== directory) throw new Error('Invalid output path')
  const content = await client.download(
    kind === 'model' ? `/model-versions/${id}/export` : `/simulations/${id}/export`,
    format,
    { signal },
  )
  await mkdir(directory, { recursive: true, mode: 0o700 })
  const temporary = resolve(directory, `.${filename}.${process.pid}.${randomUUID()}.tmp`)
  try {
    await writeFile(temporary, content, { encoding: 'utf8', mode: 0o600, flag: 'wx' })
    if (overwrite) await rename(temporary, target)
    else {
      try {
        await link(temporary, target)
        await unlink(temporary)
      } catch (error) {
        if (error.code === 'EEXIST') {
          throw new Error(`File already exists: ${target}. Use overwrite=true to replace it.`)
        }
        throw error
      }
    }
  } finally {
    await unlink(temporary).catch(() => {})
  }
  return { path: target, bytes: Buffer.byteLength(content), format, overwrite_requested: overwrite }
}

function ok(data) {
  return {
    content: [{ type: 'text', text: JSON.stringify(data, null, 2) }],
    structuredContent: data,
  }
}

function fail(error) {
  const data = {
    error: {
      code: error.code || 'mcp_error',
      message: error.message || 'MCP request failed',
      ...(error.retryAfter !== null && error.retryAfter !== undefined
        ? { retry_after_seconds: error.retryAfter }
        : {}),
      ...(error.retryable ? { retryable: true } : {}),
    },
  }
  return { ...ok(data), isError: true }
}

function combinedSignal(parent, extra) {
  if (!parent) return extra.signal
  return extra.signal ? AbortSignal.any([parent, extra.signal]) : parent
}

export function createMcpServer(client, { signal } = {}) {
  const server = new McpServer({ name: 'sdcloud', version: PACKAGE.version })
  const register = (name, config, callback) => {
    server.registerTool(name, config, async (args, extra) => {
      try {
        return ok(await callback(args, combinedSignal(signal, extra), extra))
      } catch (error) {
        return fail(error)
      }
    })
  }
  const readOnly = { readOnlyHint: true, idempotentHint: true, openWorldHint: true }

  register(
    'get_account',
    {
      title: 'Get sdCloud account and limits',
      description:
        'Read the key owner, scopes and actual API limits. No billing balance is implied.',
      inputSchema: {},
      annotations: readOnly,
    },
    (_args, signal) => client.get('/me', { signal }),
  )
  register(
    'generate_model',
    {
      title: 'Generate a system dynamics model',
      description:
        'Create a conversation and asynchronous model generation from a text description. Returns a Generation with status_url; use wait_generation. Does not claim a completed simulation.',
      inputSchema: {
        description: z.string().min(1).max(20000),
        assumption_policy: z.enum(['allow_inferred', 'require_explicit']).default('allow_inferred'),
        title: z.string().max(200).optional(),
      },
      annotations: { readOnlyHint: false, idempotentHint: true, openWorldHint: true },
    },
    (args, signal) => client.post('/models:generate', args, { signal }),
  )
  register(
    'get_generation',
    {
      title: 'Get generation status or result',
      description:
        'Read status, assistant result, canonical model links and known token usage. Reasoning text is never returned.',
      inputSchema: { generation_id: UUID },
      annotations: readOnly,
    },
    ({ generation_id }, signal) => client.get(`/generations/${generation_id}`, { signal }),
  )
  register(
    'wait_generation',
    {
      title: 'Wait for model generation',
      description:
        'Poll after 5s and then every 12s, at most 12 minutes by default. Timeout returns the current resource with wait_status=timeout; it never repeats the generation POST.',
      inputSchema: { generation_id: UUID, ...WAIT },
      annotations: readOnly,
    },
    async ({ generation_id, timeout_seconds }, signal, extra) =>
      waitForResource((cancel) => client.get(`/generations/${generation_id}`, { signal: cancel }), {
        timeoutSeconds: timeout_seconds,
        firstDelaySeconds: 5,
        intervalSeconds: 12,
        signal,
        onProgress: (resource, progress) =>
          notify(extra, progress, `Generation: ${resource.status}/${resource.stage || 'pending'}`),
      }),
  )
  register(
    'retry_generation',
    {
      title: 'Retry a failed generation',
      description:
        'Create a new retry only for an error Generation and only after explicit user confirmation. Never use this for a wait timeout or a queued/running operation.',
      inputSchema: { generation_id: UUID },
      annotations: { readOnlyHint: false, idempotentHint: true, openWorldHint: true },
    },
    ({ generation_id }, signal) =>
      client.post(`/generations/${generation_id}/retry`, undefined, { signal }),
  )
  register(
    'list_conversations',
    {
      title: 'List conversations',
      description: 'List owned conversations, newest first, with pagination.',
      inputSchema: PAGE,
      annotations: readOnly,
    },
    (args, signal) => client.get('/conversations', { query: args, signal }),
  )
  register(
    'get_conversation_history',
    {
      title: 'Get conversation messages',
      description:
        'Read ordered user/assistant messages, associated generations and model version IDs.',
      inputSchema: { conversation_id: UUID, ...PAGE },
      annotations: readOnly,
    },
    ({ conversation_id, ...page }, signal) =>
      client.get(`/conversations/${conversation_id}/messages`, { query: page, signal }),
  )
  register(
    'send_model_message',
    {
      title: 'Ask about or update a model',
      description:
        'Send a message in an existing conversation. mode=answer never creates a version; mode=update requires an existing model and creates exactly one new version or a safe error; auto uses the decision pipeline.',
      inputSchema: {
        conversation_id: UUID,
        content: z.string().min(1).max(20000),
        mode: z.enum(['auto', 'answer', 'update']).default('auto'),
        assumption_policy: z.enum(['allow_inferred', 'require_explicit']).default('allow_inferred'),
      },
      annotations: { readOnlyHint: false, idempotentHint: true, openWorldHint: true },
    },
    ({ conversation_id, ...body }, signal) =>
      client.post(`/conversations/${conversation_id}/messages`, body, { signal }),
  )
  register(
    'list_models',
    {
      title: 'List system dynamics models',
      description: 'List owned models and their latest version IDs.',
      inputSchema: PAGE,
      annotations: readOnly,
    },
    (args, signal) => client.get('/models', { query: args, signal }),
  )
  register(
    'get_model_versions',
    {
      title: 'List immutable model versions',
      description:
        'Get all saved versions of a model, newest first. Compare canonical documents instead of assuming changes from chat text.',
      inputSchema: { model_id: UUID, ...PAGE },
      annotations: readOnly,
    },
    ({ model_id, ...page }, signal) =>
      client.get(`/models/${model_id}/versions`, { query: page, signal }),
  )
  register(
    'get_model_version',
    {
      title: 'Get canonical model version',
      description:
        'Read the complete canonical ModelDocument, model hash, validation and available exports.',
      inputSchema: { model_version_id: UUID },
      annotations: readOnly,
    },
    ({ model_version_id }, signal) => client.get(`/model-versions/${model_version_id}`, { signal }),
  )
  register(
    'export_model',
    {
      title: 'Export a model to a local file',
      description:
        'Download authenticated JSON, Python, Vensim or XMILE and atomically save it in an explicitly chosen output directory. Existing files require overwrite=true.',
      inputSchema: {
        model_version_id: UUID,
        format: z.enum(['json', 'python', 'vensim', 'xmile']).default('json'),
        output_dir: z.string().min(1),
        overwrite: z.boolean().default(false),
      },
    },
    ({ model_version_id, format, output_dir, overwrite }, signal) =>
      exportArtifact(client, 'model', model_version_id, format, output_dir, overwrite, signal),
  )
  register(
    'run_simulation',
    {
      title: 'Run a model simulation',
      description:
        'Create an asynchronous numerical simulation for an immutable version. parameters supports engine, integration_method, initial_time, final_time, time_step, saveper, parameters, stock_initial, input_series, rtol and atol.',
      inputSchema: {
        model_version_id: UUID,
        parameters: z.record(z.string(), z.unknown()).default({}),
      },
      annotations: { readOnlyHint: false, idempotentHint: true, openWorldHint: true },
    },
    ({ model_version_id, parameters }, signal) =>
      client.post(`/model-versions/${model_version_id}/simulations`, { parameters }, { signal }),
  )
  register(
    'get_simulation',
    {
      title: 'Get simulation status or time series',
      description:
        'Read engine/method, fallback reason and finite time series when the simulation is done.',
      inputSchema: { simulation_id: UUID },
      annotations: readOnly,
    },
    ({ simulation_id }, signal) => client.get(`/simulations/${simulation_id}`, { signal }),
  )
  register(
    'wait_simulation',
    {
      title: 'Wait for numerical simulation',
      description:
        'Poll after 2s and then every 4s, at most 2 minutes by default. Timeout returns the current status and never creates another simulation.',
      inputSchema: {
        simulation_id: UUID,
        timeout_seconds: z.number().min(0.1).max(1800).default(120),
      },
      annotations: readOnly,
    },
    async ({ simulation_id, timeout_seconds }, signal, extra) =>
      waitForResource((cancel) => client.get(`/simulations/${simulation_id}`, { signal: cancel }), {
        timeoutSeconds: timeout_seconds,
        firstDelaySeconds: 2,
        intervalSeconds: 4,
        signal,
        onProgress: (resource, progress) =>
          notify(extra, progress, `Simulation: ${resource.status}/${resource.stage || 'pending'}`),
      }),
  )
  register(
    'export_simulation',
    {
      title: 'Export simulation time series',
      description:
        'Download authenticated JSON or CSV to an explicit output directory. Available only for a completed simulation; existing files require overwrite=true.',
      inputSchema: {
        simulation_id: UUID,
        format: z.enum(['json', 'csv']).default('json'),
        output_dir: z.string().min(1),
        overwrite: z.boolean().default(false),
      },
    },
    ({ simulation_id, format, output_dir, overwrite }, signal) =>
      exportArtifact(client, 'simulation', simulation_id, format, output_dir, overwrite, signal),
  )
  register(
    'get_model_facts',
    {
      title: 'Get verified canonical model facts',
      description:
        'Deterministic AST facts: stocks, initial conditions, parameters, equations, units and nonlinear terms. This is structural analysis, not a simulation.',
      inputSchema: { model_version_id: UUID },
      annotations: readOnly,
    },
    ({ model_version_id }, signal) =>
      client.post('/analysis/facts', { model_version_id }, { signal }),
  )
  register(
    'analyze_equilibria',
    {
      title: 'Analyze candidate equilibria numerically',
      description:
        'Run numerical root finding and local eigenvalue classification from the canonical AST. Candidates are not exhaustive and local classification does not prove global stability or chaos.',
      inputSchema: { model_version_id: UUID },
      annotations: readOnly,
    },
    ({ model_version_id }, signal) =>
      client.post('/analysis/equilibria', { model_version_id }, { signal }),
  )
  return server
}

async function notify(extra, progress, message) {
  const progressToken = extra._meta?.progressToken
  if (progressToken === undefined || !extra.sendNotification) return
  await extra
    .sendNotification({
      method: 'notifications/progress',
      params: { progressToken, progress, message },
    })
    .catch(() => {})
}

async function main() {
  const client = new SdcloudClient()
  if (process.argv.includes('--healthcheck')) {
    const [account, schema] = await Promise.all([
      client.get('/me'),
      client.get('/openapi.json', { authenticated: false }),
    ])
    process.stdout.write(
      `${JSON.stringify({ ok: true, api: client.baseUrl, scopes: account.scopes, limits: account.limits, openapi: schema.openapi }, null, 2)}\n`,
    )
    return
  }
  const controller = new AbortController()
  const server = createMcpServer(client, { signal: controller.signal })
  const transport = new StdioServerTransport()
  for (const event of ['SIGINT', 'SIGTERM']) {
    process.once(event, () => {
      controller.abort()
      void transport.close()
    })
  }
  await server.connect(transport)
  console.error('sdCloud MCP server running on stdio')
}

function invokedDirectly() {
  if (!process.argv[1]) return false
  try {
    return realpathSync(resolve(process.argv[1])) === realpathSync(fileURLToPath(import.meta.url))
  } catch {
    return false
  }
}

if (invokedDirectly()) {
  main().catch((error) => {
    console.error(`sdcloud-mcp: ${error.message}`)
    process.exitCode = 1
  })
}
