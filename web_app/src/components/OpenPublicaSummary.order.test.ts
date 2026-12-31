import { describe, expect, it } from 'vitest'
import { spokenFirst } from './OpenPublicaSummary'

describe('what people said comes before "nobody spoke" (#5821)', () => {
  const silent = 'No public speakers or written comments were recorded for ZBA-113-26.'
  const spoke = 'ZBA-118-26 drew three in-person opponents; no one spoke in favor.'
  it('in the public comment section only', () => {
    expect(spokenFirst('Public Comments & Testimony', [silent, spoke])).toEqual([spoke, silent])
    expect(spokenFirst('Key Outcomes', [silent, spoke])).toEqual([silent, spoke])
  })
  it('a resident who said "no" keeps their place', () => {
    const no = 'No new taxes, said Pat L.'
    expect(spokenFirst('Public Comment', [no, spoke])).toEqual([no, spoke])
  })
})
