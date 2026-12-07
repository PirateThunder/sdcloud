import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtemp, rm, symlink } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { test } from 'node:test'

const ROOT = resolve(import.meta.dirname, '..')

test('the MCP executable starts through a symlink and keeps stdout clean without a key', async (t) => {
  const directory = await mkdtemp(join(tmpdir(), 'sdcloud-bin-'))
  t.after(() => rm(directory, { recursive: true, force: true }))
  const executable = join(directory, 'sdcloud-mcp')
  await symlink(resolve(ROOT, 'index.js'), executable)
  const result = spawnSync(executable, ['--healthcheck'], {
    env: { PATH: process.env.PATH, HOME: directory },
    encoding: 'utf8',
  })
  assert.equal(result.status, 1)
  assert.equal(result.stdout, '')
  assert.match(result.stderr, /SDCLOUD_API_KEY is required/)
})


test('healthcheck calls only me/openapi and returns no secret', async (t) => {
  const { createServer } = await import('node:http')
  const { spawn } = await import('node:child_process')
  const calls = []
  const api = createServer((request, response) => {
    calls.push({ method: request.method, path: request.url, key: request.headers['x-api-key'] })
    response.setHeader('Content-Type', 'application/json')
    if (request.url === '/public/v1/me' && request.headers['x-api-key'] === 'sd_healthcheck-test') {
      response.end(JSON.stringify({ scopes: ['read'], limits: { active_generations: 2 } }))
    } else if (request.url === '/public/v1/openapi.json') {
      response.end(JSON.stringify({ openapi: '3.1.0' }))
    } else {
      response.statusCode = 404
      response.end(JSON.stringify({ error: { code: 'not_found', message: 'not found' } }))
    }
  })
  await new Promise((resolveListen) => api.listen(0, '127.0.0.1', resolveListen))
  t.after(() => new Promise((resolveClose) => api.close(resolveClose)))
  const address = api.address()
  const child = spawn(process.execPath, ['index.js', '--healthcheck'], {
    cwd: ROOT,
    env: {
      ...process.env,
      SDCLOUD_API_KEY: 'sd_healthcheck-test',
      SDCLOUD_API_URL: `http://127.0.0.1:${address.port}`,
    },
  })
  let stdout = ''
  let stderr = ''
  child.stdout.on('data', (chunk) => { stdout += chunk })
  child.stderr.on('data', (chunk) => { stderr += chunk })
  const exitCode = await new Promise((resolveExit) => child.once('close', resolveExit))
  assert.equal(exitCode, 0, stderr)
  const health = JSON.parse(stdout)
  assert.equal(health.ok, true)
  assert.deepEqual(health.scopes, ['read'])
  assert.equal(health.openapi, '3.1.0')
  assert.ok(!stdout.includes('sd_healthcheck-test'))
  assert.equal(calls.length, 2)
  assert.ok(calls.every((call) => call.method === 'GET'))
  assert.ok(calls.every((call) => call.path !== '/api/v1/me'))
})
