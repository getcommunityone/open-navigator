import { describe, expect, it } from 'vitest'
import { BOX_COLORS, OFFICIAL_COLORS, PUBLIC_AGAINST_COLOR, QUESTION_COLOR, stanceGroupColor } from '../components/home/storyColors'
import { CONCERN_COLORS, GROUP_COLORS, HOUSE_STYLE, HOUSE_THEME, concernColor } from './houseTheme'
import { SITE_STATUS_COLORS, UPCOMING_KIND_COLOR, positionsBoxes, statusBoxes } from './screenBoxes'
import { chartSpec } from './stanceGame'
import { PHASES, PHASE_LABEL } from './siteTimeline'
import { fixedGroupColor, groupColor, groupColors } from './groupColor'
import { specDisplay } from './displayFit'
import { TONE_COLOR } from '../components/chart/toneColors'
import { ACTION_FILL } from './topicPolicy'

const norm = (c: string) => c.toLowerCase()
const RESERVED = [BOX_COLORS.for, BOX_COLORS.against, BOX_COLORS.neutral, PUBLIC_AGAINST_COLOR, ...Object.values(OFFICIAL_COLORS)].map(norm)

describe('a stance colour means only a stance (#1674)', () => {
  it('keeps stance colours out of every non-stance palette', () => {
    const palettes: Record<string, readonly string[]> = {
      GROUP_COLORS,
      CONCERN_COLORS,
      SITE_STATUS_COLORS: Object.values(SITE_STATUS_COLORS),
      UPCOMING_KIND_COLOR: Object.values(UPCOMING_KIND_COLOR),
    }
    for (const [name, colors] of Object.entries(palettes)) {
      for (const c of colors) expect(RESERVED, `${name} holds ${c}`).not.toContain(norm(c))
    }
  })

  it('gives each non-stance group a distinct colour', () => {
    expect(new Set(GROUP_COLORS.map(norm)).size).toBe(GROUP_COLORS.length)
    expect(new Set(CONCERN_COLORS.map(norm)).size).toBe(CONCERN_COLORS.length)
  })

  it('maps every stance key and label to its box colour, and anything else to null', () => {
    const cases: Array<[string, string]> = [
      ['for', BOX_COLORS.for], ['Spoke for', BOX_COLORS.for],
      ['against', BOX_COLORS.against], ['Spoke against', BOX_COLORS.against],
      ['question', QUESTION_COLOR], ['Asked a question', QUESTION_COLOR],
      ['neutral', BOX_COLORS.neutral], ['Spoke, no side', BOX_COLORS.neutral], ['Took no side', BOX_COLORS.neutral],
    ]
    for (const [key, color] of cases) expect(stanceGroupColor(key)).toBe(color)
    for (const key of ['Operating', 'water', 'meetings', 'Other', '']) expect(stanceGroupColor(key)).toBeNull()
  })

  it('draws the speakers chart stances in their own colours even when against is the largest group', () => {
    const spec = chartSpec('positions', { available: true, totals: { speakers_for: 3, speakers_against: 20, speakers_question: 2, speakers_neutral: 5 } } as never, null, undefined)
    expect(spec).not.toBeNull()
    const byKey = Object.fromEntries(spec!.groups.map((g) => [g.key, g]))
    expect(byKey.against!.label).toBe('Spoke against')
    expect(byKey.for!.label).toBe('Spoke for')
    // The tone (set in the stylesheet) and the colour helper both resolve to the stance, not to the group's rank.
    expect(byKey.against!.tone).toBe('against')
    expect(byKey.for!.tone).toBe('for')
    expect(stanceGroupColor(byKey.against!.label)).toBe(BOX_COLORS.against)
    expect(stanceGroupColor(byKey.for!.label)).toBe(BOX_COLORS.for)
  })

  it('uses one colour per site status in the strip and the map key', () => {
    const rows = PHASES.map((p) => ({ key: PHASE_LABEL[p], count: 1 }))
    const strip = statusBoxes(rows, 'sites', 'Alabama')
    for (const g of strip.groups) expect(g.color).toBe(SITE_STATUS_COLORS[g.label])
    expect(SITE_STATUS_COLORS.Cancelled).toBe(HOUSE_THEME.neutral)
    expect(PHASE_LABEL.planned).toBe('Planned')
  })

  it('draws no side in plum in the strip, question in its tint, and the two differ', () => {
    const spec = positionsBoxes({ speakers_for: 1, speakers_against: 2, speakers_question: 3, speakers_neutral: 4 }, 'Alabama')!
    const color = (k: string) => spec.groups.find((g) => g.key === k)!.color
    expect(color('neutral')).toBe(BOX_COLORS.neutral)
    expect(color('question')).toBe(QUESTION_COLOR)
    expect(color('neutral')).not.toBe(color('question'))
    expect(QUESTION_COLOR).not.toBe(BOX_COLORS.neutral)
  })

  it('colours by entity before rank: stance, then site status, then rank without repeating a fixed colour', () => {
    expect(groupColor('Spoke against', 0)).toBe(BOX_COLORS.against)
    expect(groupColor('Planned', 0)).toBe(SITE_STATUS_COLORS.Planned)
    expect(groupColor('under_construction', 3)).toBe(SITE_STATUS_COLORS['Under construction'])
    expect(groupColor('Something else', 1)).toBe(GROUP_COLORS[1])
    const cs = groupColors([{ label: 'Operating' }, { label: 'Planned' }, { label: 'Under construction' }, { label: 'Cancelled' }, { label: 'Unknown' }])
    expect(cs.slice(0, 4)).toEqual(['Operating', 'Planned', 'Under construction', 'Cancelled'].map((k) => SITE_STATUS_COLORS[k]))
    expect(SITE_STATUS_COLORS.Operating).not.toBe(cs[4])
    expect(Object.values(SITE_STATUS_COLORS)).not.toContain(cs[4])
  })

  it('draws against in a tone chart in the same red as Spoke against on the map', () => {
    expect(TONE_COLOR.against).toBe('var(--magenta)')
    expect(TONE_COLOR.denied).toBe(TONE_COLOR.against)
    expect(HOUSE_THEME.vars['--magenta']!.toLowerCase()).toBe(BOX_COLORS.against.toLowerCase())
    expect(TONE_COLOR.for).toBe('var(--for, #15803D)')
    expect(TONE_COLOR.approved).toBe(TONE_COLOR.for)
    expect(String(HOUSE_STYLE['--for' as keyof typeof HOUSE_STYLE]).toLowerCase()).toBe(BOX_COLORS.for.toLowerCase())
    expect(HOUSE_STYLE['--no-side' as keyof typeof HOUSE_STYLE]).toBe(BOX_COLORS.neutral)
    expect(TONE_COLOR.mixed).toBe('var(--no-side, #8E6C9E)')
  })
})

// #1674, found in the browser: the Sites waffle's "Cancelled (per the source)" took a rank colour while the strip drew
// Cancelled in the neutral, and the seventh concern wrapped round to the first concern's navy.
describe('a chart keeps the colour its group already has', () => {
  it('reads a status through a trailing note in brackets', () => {
    expect(fixedGroupColor('Cancelled (per the source)')).toBe(SITE_STATUS_COLORS.Cancelled)
    expect(fixedGroupColor('Operating (75)')).toBe(SITE_STATUS_COLORS.Operating)
  })
  it("uses a group's own colour before a rank colour, and never hands that colour to another group", () => {
    const own = GROUP_COLORS[0]!
    expect(groupColors([{ label: 'First by rank' }, { label: 'Has its own', color: own }])).toEqual([GROUP_COLORS[1], own])
  })
  it('carries each group key and colour from the chart spec to its display rows', () => {
    const spec = { groups: [{ key: 'k1', label: 'One', color: '#123456', shown: 3, total: 3, dots: [] }, { key: 'k2', label: 'Two', shown: 1, total: null, dots: [] }] }
    const rows = specDisplay(spec as unknown as Parameters<typeof specDisplay>[0]).rows
    expect(rows[0]).toMatchObject({ key: 'k1', label: 'One', count: 3, color: '#123456' })
    expect(rows[1]).toMatchObject({ key: 'k2', label: 'Two', count: 1 })
  })
  it('gives the seven concerns seven different colours', () => {
    const concerns = ['traffic', 'water', 'land', 'noise', 'pollution', 'taxes', 'electricity']
    const rows = concerns.map((c) => ({ key: c, label: c, color: concernColor(c) }))
    expect(new Set(groupColors(rows)).size).toBe(7)
    expect(groupColors(rows)).toEqual(concerns.map(concernColor))
  })
})

// Review of #1688: officials voting to stop a policy is the against side, so it takes the same red as a denied item.
describe('what officials did with a policy', () => {
  it('draws a blocked action in the same colour as a denied one, and an advanced action as an approved one', () => {
    expect(ACTION_FILL.blocked).toBe(TONE_COLOR.denied)
    expect(ACTION_FILL.advanced).toBe(TONE_COLOR.approved)
  })
})
