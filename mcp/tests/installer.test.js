import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { test } from 'node:test'
import { pathToFileURL } from 'node:url'

const ROOT = resolve(import.meta.dirname, '../..')

test('installer is repeatable in a clean HOME and uses the synchronized sources', async (t) => {
  const home = await mkdtemp(join(tmpdir(), 'sdcloud-home-'))
  t.after(() => rm(home, { recursive: true, force: true }))
  const synced = spawnSync('bash', ['scripts/sync-agent-distribution.sh'], {
    cwd: ROOT,
    encoding: 'utf8',
  })
  assert.equal(synced.status, 0, synced.stderr)
  const distribution = resolve(ROOT, 'frontend/public/sdcloud')
  const environment = {
    ...process.env,
    HOME: home,
    SDCLOUD_INSTALL_BASE: pathToFileURL(distribution).href,
  }
  delete environment.SDCLOUD_API_KEY

  for (let run = 1; run <= 2; run += 1) {
    const installed = spawnSync('bash', ['frontend/public/install.sh'], {
      cwd: ROOT,
      env: environment,
      encoding: 'utf8',
      timeout: 120_000,
    })
    assert.equal(installed.status, 0, installed.stderr)
    assert.equal(installed.stdout.includes('sd_test'), false)
    assert.ok(
      existsSync(join(home, '.sdcloud/mcp/node_modules/@modelcontextprotocol/sdk/package.json')),
    )
    assert.equal(
      await readFile(join(home, '.sdcloud/mcp/index.js'), 'utf8'),
      await readFile(join(ROOT, 'mcp/index.js'), 'utf8'),
    )
    assert.equal(
      await readFile(join(home, '.sdcloud/mcp/package-lock.json'), 'utf8'),
      await readFile(join(ROOT, 'mcp/package-lock.json'), 'utf8'),
    )
    assert.equal(
      await readFile(join(home, '.agents/skills/sdcloud-system-dynamics/SKILL.md'), 'utf8'),
      await readFile(join(ROOT, 'skills/sdcloud-system-dynamics/SKILL.md'), 'utf8'),
    )
    assert.ok(existsSync(join(home, '.sdcloud/mcp/index.js')))
  }
})
