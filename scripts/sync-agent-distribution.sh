#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
destination="$root/frontend/public/sdcloud"
mkdir -p "$destination/mcp" "$destination/skill"

for file in index.js package.json package-lock.json README.md; do
  cp "$root/mcp/$file" "$destination/mcp/$file"
done
cp "$root/skills/sdcloud-system-dynamics/SKILL.md" "$destination/skill/SKILL.md"

node - "$root" <<'NODE'
const crypto = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const root = process.argv[2]
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'mcp/package.json'), 'utf8'))
const lock = JSON.parse(fs.readFileSync(path.join(root, 'mcp/package-lock.json'), 'utf8'))
if (pkg.name !== '@sdcloudai/mcp' || pkg.version !== lock.packages[''].version) {
  throw new Error('MCP package and lockfile versions do not match')
}
const skill = fs.readFileSync(path.join(root, 'skills/sdcloud-system-dynamics/SKILL.md'), 'utf8')
if (!skill.startsWith('---\nname: sdcloud-system-dynamics\n')) {
  throw new Error('Unexpected skill identity')
}
const files = ['mcp/index.js', 'mcp/package.json', 'mcp/package-lock.json', 'mcp/README.md', 'skill/SKILL.md']
const hashes = {}
for (const file of files) {
  const source = fs.readFileSync(path.join(root, file === 'skill/SKILL.md' ? 'skills/sdcloud-system-dynamics/SKILL.md' : file))
  const published = fs.readFileSync(path.join(root, 'frontend/public/sdcloud', file))
  if (!source.equals(published)) throw new Error(`Distribution mismatch: ${file}`)
  hashes[file] = crypto.createHash('sha256').update(published).digest('hex')
}
const manifest = { mcp_version: pkg.version, api_version: '1', files: hashes }
fs.writeFileSync(path.join(root, 'frontend/public/sdcloud/manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`)
console.log(`sdCloud agent distribution synchronized: MCP ${pkg.version}, ${files.length} files`)
NODE
