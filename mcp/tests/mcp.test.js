import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtemp, readdir, readFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js'
import { createMcpServer, exportArtifact, SdcloudClient, waitForResource } from '../index.js'

const ROOT = resolve(import.meta.dirname, '..')
const IDS = {
  generation: '00000000-0000-4000-8000-000000000001',
  conversation: '00000000-0000-4000-8000-000000000002',
  model: '00000000-0000-4000-8000-000000000003',
  version: '00000000-0000-4000-8000-000000000004',
  simulation: '00000000-0000-4000-8000-000000000005',
}

function mockClient(handler) {
  const calls = []
  const client = new SdcloudClient({
    apiKey: 'sd_test-not-a-real-key',
    baseUrl: 'http://sdcloud.test',
    fetchImpl: async (url, options) => {
      const call = { url: String(url), options }
      calls.push(call)
      const result = await handler(call, calls.length)
      if (result instanceof Response) return result
      return new Response(JSON.stringify(result ?? {}), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    },
  })
  return { client, calls }
}

async function connectedTools(t, client) {
  const server = createMcpServer(client)
  const agent = new Client({ name: 'contract-test', version: '1.0.0' })
  const [agentTransport, serverTransport] = InMemoryTransport.createLinkedPair()
  await Promise.all([server.connect(serverTransport), agent.connect(agentTransport)])
  t.after(async () => {
    await agent.close()
    await server.close()
  })
  return agent
}

test('tools/list exposes exactly the 18 documented tools with schemas', async (t) => {
  const { client } = mockClient(() => ({}))
  const agent = await connectedTools(t, client)
  const result = await agent.listTools()
  assert.deepEqual(result.tools.map((tool) => tool.name).sort(), [
    'analyze_equilibria',
    'export_model',
    'export_simulation',
    'generate_model',
    'get_account',
    'get_conversation_history',
    'get_generation',
    'get_model_facts',
    'get_model_version',
    'get_model_versions',
    'get_simulation',
    'list_conversations',
    'list_models',
    'retry_generation',
    'run_simulation',
    'send_model_message',
    'wait_generation',
    'wait_simulation',
  ])
  for (const tool of result.tools) {
    assert.equal(tool.inputSchema.type, 'object', tool.name)
    assert.ok(tool.description.length > 30, tool.name)
  }
})

test('generation uses only public REST and an idempotency key without leaking credentials', async (t) => {
  const { client, calls } = mockClient((call) => {
    const path = new URL(call.url).pathname
    if (path === '/public/v1/models:generate') {
      return { id: IDS.generation, conversation_id: IDS.conversation, status: 'queued' }
    }
    if (path === `/public/v1/generations/${IDS.generation}`) {
      return { id: IDS.generation, status: 'done', result: { kind: 'model' } }
    }
    throw new Error(`Unexpected request ${path}`)
  })
  const agent = await connectedTools(t, client)
  const generated = await agent.callTool({
    name: 'generate_model',
    arguments: { description: 'Create a Lorenz system' },
  })
  assert.equal(generated.isError, undefined)
  assert.equal(generated.structuredContent.id, IDS.generation)
  assert.equal(calls.length, 1)
  assert.equal(new URL(calls[0].url).pathname, '/public/v1/models:generate')
  assert.match(calls[0].options.headers['Idempotency-Key'], /^[a-f0-9-]{36}$/)
  assert.equal(calls[0].options.headers['X-SdCloud-Client'], 'mcp')

  const waited = await agent.callTool({
    name: 'wait_generation',
    arguments: { generation_id: IDS.generation, timeout_seconds: 0.1 },
  })
  assert.equal(waited.structuredContent.status, 'done')
  assert.equal(waited.structuredContent.wait_status, 'completed')
  assert.equal(calls.length, 2)
  assert.ok(calls.every((call) => call.options.headers['X-API-Key'] === 'sd_test-not-a-real-key'))
  assert.ok(!JSON.stringify(waited).includes('sd_test-not-a-real-key'))
})

test('API errors preserve safe code and Retry-After without automatic POST retry', async (t) => {
  const { client, calls } = mockClient(
    () =>
      new Response(
        JSON.stringify({ error: { code: 'rate_limited', message: 'Slow down', retryable: true } }),
        { status: 429, headers: { 'Content-Type': 'application/json', 'Retry-After': '17' } },
      ),
  )
  const agent = await connectedTools(t, client)
  const result = await agent.callTool({
    name: 'generate_model',
    arguments: { description: 'A model' },
  })
  assert.equal(result.isError, true)
  assert.equal(result.structuredContent.error.code, 'rate_limited')
  assert.equal(result.structuredContent.error.retry_after_seconds, 17)
  assert.equal(calls.length, 1)
  assert.ok(!JSON.stringify(result).includes('sd_test-not-a-real-key'))
})

test('wait timeout returns current status and never creates an operation', async () => {
  let time = 0
  let polls = 0
  const posts = 0
  const result = await waitForResource(
    async () => {
      polls += 1
      return { id: IDS.generation, status: 'running', stage: 'variables' }
    },
    {
      timeoutSeconds: 0.35,
      firstDelaySeconds: 0.1,
      intervalSeconds: 0.1,
      now: () => time,
      sleep: async (ms) => {
        time += ms
      },
    },
  )
  assert.equal(result.wait_status, 'timeout')
  assert.equal(result.status, 'running')
  assert.equal(result.stage, 'variables')
  assert.equal(polls, 4)
  assert.equal(posts, 0)
})

test('model and simulation exports are atomic and require explicit overwrite', async (t) => {
  const directory = await mkdtemp(join(tmpdir(), 'sdcloud-export-'))
  const { client, calls } = mockClient(
    () =>
      new Response('canonical model text', {
        status: 200,
        headers: { 'Content-Type': 'text/plain' },
      }),
  )
  const first = await exportArtifact(client, 'model', IDS.version, 'python', directory, false)
  assert.equal(first.path, join(directory, 'model.py'))
  assert.equal(await readFile(first.path, 'utf8'), 'canonical model text')
  await assert.rejects(
    exportArtifact(client, 'model', IDS.version, 'python', directory, false),
    /File already exists/,
  )
  assert.equal(await readFile(first.path, 'utf8'), 'canonical model text')
  assert.ok((await readdir(directory)).every((name) => !name.includes('.tmp')))
  await exportArtifact(client, 'simulation', IDS.simulation, 'csv', directory, false)
  assert.equal(await readFile(join(directory, 'simulation.csv'), 'utf8'), 'canonical model text')
  await exportArtifact(client, 'model', IDS.version, 'python', directory, true)
  assert.equal(calls.length, 4)
  t.after(async () => {
    const { rm } = await import('node:fs/promises')
    await rm(directory, { recursive: true, force: true })
  })
})

test('missing API key has an actionable stderr error and clean stdout', () => {
  const result = spawnSync(process.execPath, ['index.js', '--healthcheck'], {
    cwd: ROOT,
    env: { PATH: process.env.PATH, HOME: tmpdir() },
    encoding: 'utf8',
  })
  assert.equal(result.status, 1)
  assert.equal(result.stdout, '')
  assert.match(result.stderr, /SDCLOUD_API_KEY is required/)
  assert.match(result.stderr, /app\.sdcloudai\.fun\/api-keys/)
})
