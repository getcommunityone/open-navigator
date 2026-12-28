// Run every browser check in this folder against one running copy of the site, one at a time, and say which passed (#5467).
//
//   npm run check:browser -- [http://localhost:5173] [--only <part of a file name>] [--timeout <seconds>]
//                            [--json <file>] [--list]
//
// The site's address can also be given as `--base <address>`.
//
// The checks (`e2e/*.check.mjs`) were each written for one change and nothing ran them together. This is the keep-list
// for a redesign: run it before the new design lands and again after, and compare the two lists.
//
// It needs the web app and the API already running; it starts neither. It runs one check at a time, at low priority, so
// it doesn't load the machine. It is not part of `npm test` and doesn't run in GitHub yet.
import { spawn } from 'node:child_process'
import { mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const arg = (name, dflt) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : dflt }
const flagValues = new Set(['base', 'only', 'timeout', 'json'].map((name) => arg(name, null)))
const plain = process.argv.slice(2).find((a) => /^https?:\/\//.test(a) && !flagValues.has(a))
const base = arg('base', plain ?? 'http://localhost:5173')
const only = arg('only', null)
const timeoutSeconds = Number(arg('timeout', '180'))
const jsonFile = arg('json', null)

/** A check that takes the site's address as its first plain argument, and what else it needs after it. */
const EXTRA_ARGS = { 'explorer-compact.check.mjs': ['keep-list'] }

/** The arguments one check needs to point it at `base`: most read `--base`, a few read the first plain argument. */
const argsFor = (file, source, site) =>
  source.includes("'base'") || source.includes('--base') ? ['--base', site] : [site, ...(EXTRA_ARGS[file] ?? [])]

const files = readdirSync(here).filter((f) => f.endsWith('.check.mjs') && (!only || f.includes(only))).sort()

if (process.argv.includes('--list')) {
  for (const f of files) console.log(f)
  process.exit(0)
}
if (!files.length) {
  console.error(only ? `No check has "${only}" in its name.` : 'No checks found.')
  process.exit(2)
}

const reachable = await fetch(base, { signal: AbortSignal.timeout(10_000) }).then((r) => r.ok, () => false)
if (!reachable) {
  console.error(`Nothing answered at ${base}. Start the site first, or pass --base <address>.`)
  process.exit(2)
}

const shots = mkdtempSync(join(tmpdir(), 'keep-list-shots-'))

/** Run one check. Resolves with how it ended and the last lines it printed. */
const run = (file) =>
  new Promise((resolve) => {
    const started = Date.now()
    const source = readFileSync(join(here, file), 'utf8')
    const child = spawn('nice', ['-n', '10', process.execPath, join(here, file), ...argsFor(file, source, base)], {
      cwd: dirname(here),
      env: { ...process.env, BASE_URL: base, SHOTS_DIR: shots },
      stdio: ['ignore', 'pipe', 'pipe'],
    })
    let out = ''
    const keep = (chunk) => { out = (out + chunk).slice(-4000) }
    child.stdout.on('data', keep)
    child.stderr.on('data', keep)
    let timedOut = false
    const timer = setTimeout(() => { timedOut = true; child.kill('SIGKILL') }, timeoutSeconds * 1000)
    child.on('close', (code) => {
      clearTimeout(timer)
      const result = timedOut ? 'timeout' : code === 0 ? 'pass' : 'fail'
      const tail = out.trim().split('\n').slice(-6)
      const failing = out.split('\n').filter((line) => /\bFAIL\b|Error:|✗/.test(line)).slice(0, 6)
      resolve({ file, result, seconds: Math.round((Date.now() - started) / 1000), lines: result === 'pass' ? [] : failing.length ? failing : tail })
    })
  })

console.log(`${files.length} browser checks against ${base}, one at a time (limit ${timeoutSeconds} s each)\n`)
const results = []
for (const file of files) {
  const r = await run(file)
  results.push(r)
  console.log(`${r.result.toUpperCase().padEnd(7)} ${String(r.seconds).padStart(4)} s  ${file}`)
  for (const line of r.lines) console.log(`               ${line.trim().slice(0, 200)}`)
}

const count = (kind) => results.filter((r) => r.result === kind).length
console.log(`\n${count('pass')} passed, ${count('fail')} failed, ${count('timeout')} timed out, of ${results.length}`)
if (jsonFile) {
  writeFileSync(jsonFile, `${JSON.stringify({ base, ran_at: new Date().toISOString(), results }, null, 2)}\n`)
  console.log(`Results written to ${jsonFile}`)
}
process.exit(count('pass') === results.length ? 0 : 1)
