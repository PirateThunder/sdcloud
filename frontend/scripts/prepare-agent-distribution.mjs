import { spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const repository = resolve(frontend, '..')
const synchronizer = resolve(repository, 'scripts/sync-agent-distribution.sh')

if (existsSync(synchronizer)) {
  const result = spawnSync('bash', [synchronizer], { stdio: 'inherit' })
  if (result.status !== 0) process.exit(result.status || 1)
} else {
  const publicRoot = resolve(frontend, 'public/sdcloud')
  const manifest = JSON.parse(readFileSync(resolve(publicRoot, 'manifest.json'), 'utf8'))
  for (const [file, expected] of Object.entries(manifest.files)) {
    const content = readFileSync(resolve(publicRoot, file))
    const actual = createHash('sha256').update(content).digest('hex')
    if (actual !== expected) throw new Error(`Agent distribution checksum mismatch: ${file}`)
  }
  const pkg = JSON.parse(readFileSync(resolve(publicRoot, 'mcp/package.json'), 'utf8'))
  const lock = JSON.parse(readFileSync(resolve(publicRoot, 'mcp/package-lock.json'), 'utf8'))
  if (pkg.version !== manifest.mcp_version || pkg.version !== lock.packages[''].version) {
    throw new Error('Agent distribution version mismatch')
  }
  console.log(`Verified packaged sdCloud agent distribution: MCP ${pkg.version}`)
}
