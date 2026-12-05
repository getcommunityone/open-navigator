import { describe, expect, it } from 'vitest'
import {
  availableGroupings,
  groupLabel,
  groupRecords,
  layoutMatrix,
  matrixHeightAt,
  MAX_PLACE_GROUPS,
  outcomeFromDc,
  outcomeFromText,
  overlayContentFor,
  sideFromLean,
  type MatrixRecord,
} from './unitMatrix'

const rec = (facets: MatrixRecord['facets'], nativeKey?: string): MatrixRecord => ({ facets, nativeKey })

describe('groupings offered', () => {
  it('offers a grouping only when the records carry its field', () => {
    const rs = [rec({ year: '2026', state: 'TX' }), rec({ year: '2025', state: 'TX' })]
    expect(availableGroupings(rs, false, 'state')).toEqual(['all', 'year', 'place'])
    expect(availableGroupings(rs, false, 'town')).toEqual(['all', 'year'])
    expect(availableGroupings([rec({ outcome: 'approved', side: 'against' })], true, 'state')).toEqual(['all', 'native', 'outcome', 'side'])
  })
})

describe('groupRecords', () => {
  const rs = [
    rec({ year: '2026', outcome: 'approved', side: 'against' }, 'a'),
    rec({ year: '2026', outcome: 'denied' }, 'a'),
    rec({ year: '2025', outcome: 'approved', side: 'no_side' }, 'b'),
    rec({ year: null }, 'b'),
  ]

  it('All is one block at 100%', () => {
    const g = groupRecords(rs, 'all')
    expect(g).toHaveLength(1)
    expect(g[0]).toMatchObject({ count: 4, pct: 100 })
  })

  it('groups by year newest first, with undated records last, and percentages from the counts', () => {
    const g = groupRecords(rs, 'year')
    expect(g.map((x) => [x.label, x.count, x.pct])).toEqual([
      ['2026', 2, 50],
      ['2025', 1, 25],
      ['Date not given', 1, 25],
    ])
    expect(g.reduce((a, x) => a + x.count, 0)).toBe(rs.length)
  })

  it('groups outcomes in a fixed order and never draws a zero group', () => {
    const g = groupRecords(rs, 'outcome')
    expect(g.map((x) => x.label)).toEqual(['Approved', 'Denied', 'Not screened'])
    expect(g.every((x) => x.count > 0)).toBe(true)
    expect(g[0]!.tone).toBe('approved')
    expect(groupRecords(rs, 'side').map((x) => [x.label, x.count])).toEqual([
      ['Public mostly opposed', 1],
      ['Spoke, no side', 1],
      ['Not screened', 2],
    ])
  })

  it('keeps the chart’s own groups in their order', () => {
    const g = groupRecords(rs, 'native', { native: [{ key: 'b', label: 'Without debate' }, { key: 'a', label: 'Debated' }, { key: 'z', label: 'Empty' }] })
    expect(g.map((x) => [x.label, x.count])).toEqual([
      ['Without debate', 2],
      ['Debated', 2],
    ])
  })

  it('folds places past the cap into one real "Other places" count', () => {
    const many = Array.from({ length: 12 }, (_, i) => rec({ state: `S${String(i).padStart(2, '0')}` }))
    many.push(rec({ state: 'S00' }))
    const g = groupRecords(many, 'place', { placeGrain: 'state', placeLabel: (k) => `State ${k}` })
    expect(g).toHaveLength(MAX_PLACE_GROUPS + 1)
    expect(g[0]).toMatchObject({ label: 'State S00', count: 2 })
    expect(g[g.length - 1]).toMatchObject({ key: 'other', label: 'Other places (4)', count: 4 })
    expect(g.reduce((a, x) => a + x.count, 0)).toBe(13)
  })

  it('labels a block "Name · N (x%)"', () => {
    expect(groupLabel({ label: 'Approved', count: 1234, pct: 40 })).toBe('Approved · 1,234 (40.0%)')
  })
})

describe('layoutMatrix', () => {
  it('gives every record a square and keeps record i at index i across groupings', () => {
    const rs = [rec({ year: '2026' }), rec({ year: '2025' }), rec({ year: '2026' })]
    const all = layoutMatrix(3, groupRecords(rs, 'all'), 600, 'all')
    const by = layoutMatrix(3, groupRecords(rs, 'year'), 600, 'year')
    expect(all.squares).toHaveLength(3)
    expect(by.squares).toHaveLength(3)
    // record 2 (2026) moves next to record 0 in the 2026 block
    expect(by.squares[2]!.y).toBe(by.squares[0]!.y)
    expect(by.labels.map((l) => l.text)).toEqual(['2026 · 2 (66.7%)', '2025 · 1 (33.3%)'])
  })

  it('puts a small block under the shorter column, with no empty space under it (#1709)', () => {
    const rs = [...Array.from({ length: 120 }, () => rec({ year: "2026" })), ...Array.from({ length: 4 }, () => rec({ year: '2025' })), rec({ year: '2024' })]
    const l = layoutMatrix(rs.length, groupRecords(rs, 'year'), 900, 'year')
    const [a, b, c] = l.labels
    expect(b!.x).toBeGreaterThan(a!.x) // the second block is beside the first
    expect(c!.x).toBe(b!.x) // the third goes under the second, not under the tall first block
    expect(c!.y).toBeLessThan(l.labels[0]!.top + l.labels[0]!.height)
  })
})

describe('field readers', () => {
  it('maps the AI readings and recorded outcome text', () => {
    expect(outcomeFromDc('tabled_or_deferred')).toBe('tabled')
    expect(outcomeFromDc('no_data_center_item')).toBeNull()
    expect(outcomeFromText('Approved with conditions')).toBe('approved')
    expect(outcomeFromText('Deferred')).toBe('tabled')
    expect(outcomeFromText('Discussion')).toBe('no_action')
    expect(outcomeFromText('')).toBeNull()
    expect(sideFromLean('mostly_opposed')).toBe('against')
    expect(sideFromLean(null)).toBeNull()
  })
})

describe('side labels in topic words (#1200)', () => {
  it('names the "By who spoke" groups with the topic position words', async () => {
    const { groupRecords, sideLabelsFor } = await import('./unitMatrix')
    const { topicPositions } = await import('./topicPositions')
    const recs = [{ facets: { side: 'against' as const } }, { facets: { side: 'no_side' as const } }]
    const g = groupRecords(recs, 'side', { sideLabels: sideLabelsFor(topicPositions('data-centers')) })
    expect(g.map((x) => x.label)).toEqual(['Against data centers', "Public didn't speak on it"])
  })
})

describe('overlayContentFor: what an open record says (#1700)', () => {
  // Test-only wording: nothing here is served by the app.
  const row = (title: string, group = 'Operating') => ({ group, d: { title, place: 'Testland', date: '2024-01-02', source: { name: 'Test Source', url: null } } })
  const records = [row('A'), row('B', 'Planned'), row('C')]

  it('says a record in the square’s own words', () => {
    expect(overlayContentFor({ kind: 'one', i: 1 }, records, 'test site')).toEqual({
      kind: 'record',
      name: 'B',
      lines: ['Planned', 'Testland · 2024-01-02'],
      source: { name: 'Test Source', url: null },
    })
  })
  it('lists the squares to choose from, in the order given', () => {
    expect(overlayContentFor({ kind: 'many', ids: [2, 0] }, records, 'test site')).toEqual({
      kind: 'choices',
      heading: '2 test sites here',
      rows: [
        { id: '2', name: 'C', note: 'Operating' },
        { id: '0', name: 'A', note: 'Operating' },
      ],
    })
  })
  it('says nothing when a square it points at is no longer drawn (a smaller place, for one render)', () => {
    expect(overlayContentFor({ kind: 'one', i: 7 }, records, 'test site')).toBeNull()
    expect(overlayContentFor({ kind: 'many', ids: [0, 7] }, records, 'test site')).toBeNull()
    expect(overlayContentFor({ kind: 'many', ids: [0, 1] }, [], 'test site')).toBeNull()
  })
  it('says nothing when nothing is open', () => {
    expect(overlayContentFor(null, records, 'test site')).toBeNull()
  })
})

describe('matrixHeightAt: how tall the chart is drawn in a box of a given width (#1731)', () => {
  const rs: MatrixRecord[] = Array.from({ length: 37 }, (_, i) => ({ d: { title: `site ${i}` }, nativeKey: i % 3 === 0 ? 'operating' : 'planned' }) as unknown as MatrixRecord)
  const groups = groupRecords(rs, 'all')

  it('is the height of the layout for that width, since the chart fills its box', () => {
    expect(matrixHeightAt(37, groups, 'all', 340)).toBeCloseTo(layoutMatrix(37, groups, 340, 'all').height, 6)
    expect(matrixHeightAt(37, groups, 'all', 567)).toBeCloseTo(layoutMatrix(37, groups, 567, 'all').height, 6)
  })

  it('scales the narrowest layout down for a box narrower than it', () => {
    // The layout is never drawn for less than 260 wide; in a 130px box that drawing is shown at half size.
    expect(matrixHeightAt(37, groups, 'all', 130)).toBeCloseTo(layoutMatrix(37, groups, 260, 'all').height / 2, 6)
  })

  it('has no height in a box with no width', () => {
    expect(matrixHeightAt(37, groups, 'all', 0)).toBe(0)
  })
})
