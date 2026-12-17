import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { BODY_MEETINGS_LIMIT } from './governingBodies'

// The board page asked for 50 meetings while the API allows 25, so every board page showed an error (#4210).
describe('the board page asks for no more meetings than the API allows', () => {
  it('stays within the limit of GET /api/bodies/{id}', () => {
    const route = readFileSync(join(__dirname, '../../../api/routes/governing_bodies.py'), 'utf8')
    const max = /async def get_body\([^)]*limit: int = Query\([^)]*le=(\d+)/.exec(route)?.[1]
    expect(max).toBeDefined()
    expect(BODY_MEETINGS_LIMIT).toBeLessThanOrEqual(Number(max))
  })
})
