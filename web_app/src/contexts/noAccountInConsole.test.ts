// Nothing about the reader is written to the browser's console (#5536; AGENTS.md, "Our users' data").
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const src = readFileSync(new URL('./AuthContext.tsx', import.meta.url), 'utf8')
/** Each console call with all of its arguments, however many lines they take. */
const calls = src.split(/\bconsole\.\w+\(/).slice(1).map((rest) => {
  let depth = 1
  let end = 0
  while (depth > 0 && end < rest.length) {
    if (rest[end] === '(') depth++
    if (rest[end] === ')') depth--
    end++
  }
  // The words of the message may say "user"; what matters is the values passed with it.
  return rest.slice(0, end - 1).replace(/'[^']*'/g, '')
})

describe('reading the account', () => {
  it('logs no field of the account and no token', () => {
    expect(calls.length).toBeGreaterThan(0)
    for (const call of calls) expect(call).not.toMatch(/userData|\buser\b|email|full_name|avatar|token/i)
  })
})
