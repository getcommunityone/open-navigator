// @vitest-environment node
// How much is on record (#5815), on the Places page and at the top of Home. Every figure here is a test stand-in.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const answer = vi.hoisted(() => ({ data: undefined as unknown, keys: [] as unknown[] }))
vi.mock('@tanstack/react-query', () => ({
  useQuery: (o: { queryKey: unknown }) => {
    answer.keys.push(o.queryKey)
    return { data: answer.data }
  },
}))

import RecordTotals from './RecordTotals'

const draw = (props: Parameters<typeof RecordTotals>[0] = {}) => renderToStaticMarkup(<RecordTotals {...props} />).replace(/<style>[\s\S]*?<\/style>/, '')
const FULL = {
  available: true,
  governments: 1234,
  governments_by_kind: [{ kind: 'city', governments: 1200 }, { kind: 'school_district', governments: 34 }],
  meetings: 56789,
  officials: 4321,
}

beforeEach(() => {
  answer.data = FULL
  answer.keys = []
})

describe('how much is on record', () => {
  it('shows the three figures as served, with one explanation', () => {
    const html = draw()
    expect(html).toContain('<dd>1,234</dd>')
    expect(html).toContain('<dd>56,789</dd>')
    expect(html).toContain('<dd>4,321</dd>')
    expect(html.split('How this was calculated').length - 1).toBe(1)
    expect(html).not.toContain('1,200 cities')
  })

  it('says local officials on a phone too, so it is not read as the count on the Officials button (#5888)', () => {
    // .rt-long is the word a phone leaves out. This count is people in local office; the button's is every office on record, state legislators included.
    const words = draw().match(/<dt>.*?<\/dt>/g)!.map((dt) => dt.replace(/<span class="rt-long">.*?<\/span>/, '').replace(/<button[\s\S]*/, '').replace(/<[^>]+>/g, '').trim())
    expect(words).toEqual(['governments', 'transcripts', 'local officials'])
    const header = readFileSync(resolve(process.cwd(), 'src/components/HeaderSearch.tsx'), 'utf8')
    expect(header).toContain("label: 'Officials', params: { types: 'leaders' }")
  })

  it('says how many of each kind where asked', () => {
    expect(draw({ kinds: true })).toContain('1,200 cities · 34 school districts')
  })

  it('leaves out a figure that can’t be read, and never shows a zero for it', () => {
    answer.data = { ...FULL, officials: null, meetings: 0 }
    const html = draw()
    expect(html.split('<dd>').length - 1).toBe(1)
    expect(html).not.toContain('officials')
    expect(html).toContain('How this was calculated')
  })

  it('draws nothing while loading, or with no figure at all', () => {
    answer.data = undefined
    expect(draw()).toBe('')
    answer.data = { available: false, governments: null, governments_by_kind: [], meetings: null, officials: null }
    expect(draw({ kinds: true })).toBe('')
  })

  it('is the one source of these figures on both pages (#5103)', () => {
    const src = (p: string) => readFileSync(resolve(process.cwd(), 'src', p), 'utf8')
    expect(src('pages/JurisdictionsSearch.tsx')).toContain('<RecordTotals kinds />')
    expect(src('components/home/HomeHero.tsx')).toContain('<RecordTotals tone="dark" />')
    draw()
    draw({ tone: 'dark' })
    expect(answer.keys[0]).toEqual(answer.keys[1])
  })
})
