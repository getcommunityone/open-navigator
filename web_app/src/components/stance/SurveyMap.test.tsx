import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { SurveyMapFrame } from './SurveyMap'
import { SURVEY_NO_ESTIMATE, SURVEY_OPPOSE_RAMP, SURVEY_RAMP, areaReadout, surveyRampFor, formatPeriod, surveyFill, surveyHowText, surveyTitle } from './surveyMap'
import type { Feat } from '../../lib/dotMatrix'
import type { SurveyArea, SurveyMeasure, TopicSurveyMap } from '../../api/topics'
import { BOX_COLORS } from '../home/storyColors'

// Fixtures live in this test only: they are never served.
const measure = (o: Partial<SurveyMeasure> = {}): SurveyMeasure => ({
  measure_id: 'fx-measure',
  kind: 'experience',
  publisher: 'Test Publisher',
  survey_name: 'Test Survey',
  measure_label: 'Adults without health insurance',
  definition: 'Share of adults aged 18 to 64 with no health insurance.',
  population: 'Adults aged 18 to 64',
  unit: 'percent',
  higher_means: null,
  is_modelled: true,
  area_level: 'county',
  period_start: '2023-01-01',
  period_end: '2023-12-31',
  source_url: 'https://example.org/source',
  citation_text: 'Test Publisher, Test Survey, 2023.',
  ...o,
})
const area = (fips: string, v: number | null, name: string, lo: number | null = null, hi: number | null = null): SurveyArea => ({
  jurisdiction_id: `j-${fips}`, fips_code: fips, state_code: 'AL', state: 'Alabama', county_name: name, value_pct: v, ci_low: lo, ci_high: hi, sample_size: null,
})
const sq = (id: string, x: number): Feat => ({ id, name: id, polys: [[[[x, 0], [x + 9, 0], [x + 9, 9], [x, 9]]]], bbox: [x, 0, x + 9, 9] })
const data = (m: SurveyMeasure, areas: SurveyArea[]): TopicSurveyMap => ({ topic_id: 1, topic_slug: 'fx', state_code: null, available: true, measure: m, areas })

describe('SurveyMapFrame (#3112)', () => {
  const rows = [area('01001', 8, 'Autauga', 6.5, 9.5), area('01003', 20, 'Baldwin'), area('01005', null, 'Barbour')]
  const feats = [sq('01001', 0), sq('01003', 10), sq('01005', 20), sq('01007', 30)]
  const html = renderToStaticMarkup(<SurveyMapFrame data={data(measure(), rows)} stateCode="AL" feats={feats} />)

  it('titles the map in plain words from the real rows: where the share is highest, inside a ChartFrame', () => {
    expect(html).toContain('data-chart-frame')
    expect(html).toContain('In Alabama, Baldwin County has the largest share of adults without health insurance: 20%')
  })
  it('names the county with its state on the national map', () => {
    const rowsUS = [area('01001', 8, 'Autauga'), { ...area('48427', 43.5, 'Starr'), state_code: 'TX', state: 'Texas' }]
    const us = renderToStaticMarkup(<SurveyMapFrame data={data(measure(), rowsUS)} stateCode={null} feats={feats} />)
    expect(us).toContain('Starr County, Texas has the largest share of adults without health insurance: 43.5%')
  })
  it('says how old the data is under the map, not only behind the ⓘ', () => {
    expect(html).toMatch(/data-survey-credit[^>]*>[^<]*· data from /)
  })
  it('names Survey and the place in the scope label', () => {
    expect(html).toContain('Survey: Adults without health insurance · Alabama, by county')
  })
  it('draws from the one palette: lightest and darkest steps, plain where there is no estimate, and the legend says so', () => {
    expect(html).toContain(`fill="${SURVEY_RAMP[0]}"`)
    expect(html).toContain(`fill="${SURVEY_RAMP[SURVEY_RAMP.length - 1]}"`)
    expect(html).toContain(`fill="${SURVEY_NO_ESTIMATE}"`)
    expect(html).toContain('No survey estimate')
    expect(html).toContain('8% (lightest) to 20% (darkest)')
    expect(html).not.toMatch(/#(22c55e|16a34a|ef4444|dc2626)/i)
  })
  it('has no locations switch', () => {
    expect(html).not.toContain('data-layer-switch')
  })
  it('puts the publisher, period (formatted), measure, modelled note and citation behind the info button, with the source link', () => {
    expect(html).toContain('aria-label="How this was calculated"')
    expect(surveyHowText(measure())).toContain('Period: 2023.')
    expect(surveyHowText(measure())).toContain('modelled estimate')
    expect(surveyHowText(measure())).toContain('Cite as: Test Publisher, Test Survey, 2023.')
  })
  it('says what it has no data for instead of inventing: an empty scope', () => {
    const empty = renderToStaticMarkup(<SurveyMapFrame data={data(measure(), [])} stateCode="AL" feats={feats} />)
    expect(empty).toContain('Adults without health insurance: no survey estimate for Alabama')
    expect(empty).toContain('No survey estimates for Alabama.')
    expect(empty).toContain('No survey estimate')
  })
  it('a state-level survey on a drilled state keeps one shade and says it is not reported by county', () => {
    const st = measure({ area_level: 'state', measure_label: 'Adults behind on rent' })
    const rowsS: SurveyArea[] = [
      { ...area('01', 10, ''), county_name: null },
      { ...area('02', 30, ''), county_name: null, state_code: 'AK', state: 'Alaska' },
    ]
    const h = renderToStaticMarkup(<SurveyMapFrame data={data(st, rowsS)} stateCode="AL" feats={[sq('01', 0)]} />)
    expect(h).toContain('This survey isn’t reported by county.')
    expect(h).toContain('10% of adults behind on rent in Alabama')
    expect(h).toContain(`fill="${SURVEY_RAMP[0]}"`)
  })
})

describe('survey helpers', () => {
  it('surveyFill: five steps on the real range, plain for null', () => {
    expect(surveyFill(null, 0, 10)).toBe(SURVEY_NO_ESTIMATE)
    expect(surveyFill(0, 0, 10)).toBe(SURVEY_RAMP[0])
    expect(surveyFill(10, 0, 10)).toBe(SURVEY_RAMP[4])
  })
  it('formats periods rather than showing ISO dates', () => {
    expect(formatPeriod('2024-08-20', '2024-09-16')).toBe('Aug 20 to Sep 16, 2024')
    expect(formatPeriod('2023-01-01', '2023-12-31')).toBe('2023')
    expect(formatPeriod(null, null)).toBeNull()
  })
  it('hover line carries the name, value with % and the 95% interval where present', () => {
    expect(areaReadout(area('01001', 8.25, 'Autauga', 6.5, 9.5), '')).toBe('Autauga County: 8.3% (95% interval 6.5% to 9.5%)')
    expect(areaReadout(area('01003', 20, 'Baldwin'), '')).toBe('Baldwin County: 20%')
    expect(areaReadout(null, 'Somewhere')).toBe('Somewhere: no survey estimate')
  })
  it('title falls back to a plain description with no estimates', () => {
    expect(surveyTitle(measure(), [], null)).toBe('Adults without health insurance: no survey estimate for the country')
  })
  it('explains a Connecticut county with no estimate: the survey reports planning regions', () => {
    expect(areaReadout(null, 'Hartford', '09003')).toBe('Hartford: Not available: Connecticut reports by planning region since 2022')
    expect(areaReadout(null, 'Autauga', '01001')).toBe('Autauga: no survey estimate')
  })
})

describe('state opinion polls (#3444)', () => {
  const pollMeasure = measure({ kind: 'opinion', area_level: 'state', is_modelled: false, measure_label: 'Voters opposed to a data center in their community' })
  const poll = (fips: string, code: string, st: string, v: number): SurveyArea => ({
    jurisdiction_id: `j-${fips}`, fips_code: fips, state_code: code, state: st, county_name: null, value_pct: v, ci_low: null, ci_high: null,
    sample_size: 500, pollster: 'Test Poll', question_text: 'Test question?', population: 'registered voters',
    field_start: '2026-06-05', field_end: '2026-06-12', favor_label: 'Favor', favor_pct: 20, unsure_pct: 10, poll_url: 'https://example.org/poll',
  })
  const rows = [poll('01', 'AL', 'Alabama', 70), poll('02', 'AK', 'Alaska', 40)]

  it('counts the states where most of those polled oppose, instead of ranking polls that asked different questions', () => {
    expect(surveyTitle(pollMeasure, rows, null)).toBe('Voters opposed to a data center in their community: a majority in 1 of the 2 states with a poll')
    expect(surveyTitle(pollMeasure, [rows[0]!], 'Alabama')).toBe('70% in Alabama: voters opposed to a data center in their community')
  })

  it('reads out each state poll with its own shares, pollster, dates, sample and exact question', () => {
    expect(areaReadout(rows[0]!, 'Alabama')).toBe(
      'Alabama: 70% oppose, 20% favor, 10% unsure. Test Poll, Jun 5 to Jun 12, 2026, 500 registered voters. Asked: “Test question?”',
    )
  })

  it('says no state poll found for the plain states', () => {
    const html = renderToStaticMarkup(<SurveyMapFrame data={data(pollMeasure, rows)} stateCode={null} feats={[sq('01', 0), sq('02', 10), sq('04', 20)]} />)
    expect(html).toContain('No state poll found')
  })

  it('shades the share opposed in the site red, light to dark, on the map and in the key (#3457)', () => {
    const html = renderToStaticMarkup(<SurveyMapFrame data={data(pollMeasure, rows)} stateCode={null} feats={[sq('01', 0), sq('02', 10), sq('04', 20)]} />)
    expect(html).toContain(`fill="${SURVEY_OPPOSE_RAMP[0]}"`)
    expect(html).toContain(`fill="${SURVEY_OPPOSE_RAMP[SURVEY_OPPOSE_RAMP.length - 1]}"`)
    for (const c of SURVEY_RAMP) expect(html).not.toContain(`fill="${c}"`)
    expect(SURVEY_OPPOSE_RAMP[SURVEY_OPPOSE_RAMP.length - 1]).toBe(BOX_COLORS.against.toUpperCase())
    expect(surveyRampFor(pollMeasure)).toBe(SURVEY_OPPOSE_RAMP)
    expect(surveyRampFor(measure())).toBe(SURVEY_RAMP)
  })
})
