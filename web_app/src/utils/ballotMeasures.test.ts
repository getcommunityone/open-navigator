import { describe, expect, it } from 'vitest'
import type { BallotMeasure, TopicBallotMeasuresResponse } from '../api/topicBallotMeasures'
import { ballotAvailability, ballotHeadline, ballotLabel, ballotResultText } from './ballotMeasures'

const m = (o: Partial<BallotMeasure> = {}): BallotMeasure => ({
  ballot_measure_result_id: 'm1', state_code: 'CA', state: 'California', election_year: '2024', election_date: '2024-11-05',
  measure_title: 'The Homelessness, Drug Addiction and Theft Reduction Act', measure_summary: null, measure_type: 'Initiative',
  ballot_label: 'Prop 36', status: 'passed', passed: true, yes_share: 0.7062, matched_term: 'homeless',
  source_url: 'https://ncsl.example', source_name: 'NCSL', ...o,
})
const resp = (measures: BallotMeasure[], o: Partial<TopicBallotMeasuresResponse> = {}): TopicBallotMeasuresResponse => ({
  topic_id: 100018, topic_slug: 'homelessness-and-shelters', state_code: null, state: null, available: true,
  total: measures.length,
  counts: {
    passed: measures.filter((x) => x.status === 'passed').length,
    failed: measures.filter((x) => x.status === 'failed').length,
    upcoming: measures.filter((x) => x.status === 'upcoming').length,
    result_not_loaded: measures.filter((x) => x.status === 'result_not_loaded').length,
  },
  states_with_measures: new Set(measures.map((x) => x.state_code)).size, measures,
  match_evidence: '', source_name: 'NCSL', source_url: 'https://ncsl.example', ...o,
})

describe('ballotAvailability', () => {
  it('drops the screen when the scope has no measure or the mart is not published', () => {
    expect(ballotAvailability('loading')).toBe('loading')
    expect(ballotAvailability('error')).toBe('error')
    expect(ballotAvailability('ready', resp([]))).toBe('empty')
    expect(ballotAvailability('ready', resp([m()], { available: false }))).toBe('empty')
    expect(ballotAvailability('ready', resp([m()]))).toBe('ready')
  })
})

describe('ballotResultText', () => {
  it('says the result and the yes share, never a result that is not loaded', () => {
    expect(ballotResultText(m())).toBe('Passed, 70.6% yes')
    expect(ballotResultText(m({ status: 'failed', passed: false, yes_share: 0.452 }))).toBe('Failed, 45.2% yes')
    expect(ballotResultText(m({ status: 'passed', yes_share: null }))).toBe('Passed')
    expect(ballotResultText(m({ status: 'upcoming', passed: null, yes_share: null }))).toBe('On the ballot')
    expect(ballotResultText(m({ status: 'result_not_loaded', passed: null, yes_share: null }))).toBe('Result not loaded')
  })
})

describe('ballotHeadline', () => {
  it('national: counts the decided measures and the states', () => {
    const d = resp([m(), m({ ballot_measure_result_id: 'm2', state_code: 'AZ' }), m({ ballot_measure_result_id: 'm3', status: 'failed', passed: false })])
    expect(ballotHeadline(d, 'homelessness and shelters', null)).toBe(
      'Voters in 2 states decided 3 statewide measures on homelessness and shelters: 2 passed, 1 failed.',
    )
  })
  it('a state: names the state and leads with what is on the ballot next', () => {
    const d = resp([m({ status: 'upcoming', passed: null, yes_share: null }), m({ ballot_measure_result_id: 'm2' })], { state_code: 'CA', state: 'California' })
    expect(ballotHeadline(d, 'homelessness and shelters', 'California')).toBe(
      'California has 1 statewide measure on homelessness and shelters on the ballot, and voters decided 1 before: 1 passed.',
    )
  })
  it('one decided measure reads in the singular', () => {
    expect(ballotHeadline(resp([m()], { state: 'California' }), 'traffic safety', 'California')).toBe(
      'California voters decided 1 statewide measure on traffic safety: 1 passed.',
    )
  })
})

describe('ballotLabel', () => {
  it('keeps a real ballot name and drops an id number or a date', () => {
    expect(ballotLabel(m({ ballot_label: 'Proposition 36' }))).toBe('Proposition 36')
    expect(ballotLabel(m({ ballot_label: '1595' }))).toBeNull()
    expect(ballotLabel(m({ ballot_label: '3/3/2024' }))).toBeNull()
    expect(ballotLabel(m({ ballot_label: '' }))).toBeNull()
  })
})
