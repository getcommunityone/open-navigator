// Statewide ballot measures on a topic (#2105): the story screen's availability, headline and result wording.
// A separate signal from what was said at meetings: shown on its own screen, never blended into the meeting map's colours.
import type { BallotMeasure, TopicBallotMeasuresResponse } from '../api/topicBallotMeasures'

type LoadState = 'loading' | 'error' | 'ready'

const fmt = (n: number) => n.toLocaleString('en-US')
const measures = (n: number) => `${fmt(n)} statewide ${n === 1 ? 'measure' : 'measures'}`

/** The screen drops out when the scope has no measure on the topic (listed on the story quality report). */
export function ballotAvailability(load: LoadState, data?: TopicBallotMeasuresResponse | null): 'loading' | 'error' | 'ready' | 'empty' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false || (data.total ?? 0) <= 0) return 'empty'
  return 'ready'
}

/** "Passed, 70.6% yes" — the yes share only when the source has one; a missing result is said as missing. */
export function ballotResultText(m: BallotMeasure): string {
  const share = m.yes_share != null ? `, ${(m.yes_share * 100).toFixed(1)}% yes` : ''
  switch (m.status) {
    case 'passed':
      return `Passed${share}`
    case 'failed':
      return `Failed${share}`
    case 'upcoming':
      return 'On the ballot'
    default:
      return 'Result not loaded'
  }
}

function tally(c: TopicBallotMeasuresResponse['counts']): string {
  const parts = [c.passed ? `${fmt(c.passed)} passed` : '', c.failed ? `${fmt(c.failed)} failed` : ''].filter(Boolean)
  return parts.join(', ')
}

/** The screen's headline: what voters decided in the scope, and what is on the ballot next. */
export function ballotHeadline(d: TopicBallotMeasuresResponse | undefined, topic: string, stateName: string | null): string {
  if (!d || d.total <= 0) return `Statewide ballot measures on ${topic}.`
  const c = d.counts
  const decided = c.passed + c.failed
  const t = tally(c)
  if (stateName) {
    if (c.upcoming > 0) {
      const before = decided > 0 ? `, and voters decided ${fmt(decided)} before${t ? `: ${t}` : ''}` : ''
      return `${stateName} has ${measures(c.upcoming)} on ${topic} on the ballot${before}.`
    }
    if (decided > 0) return `${stateName} voters decided ${measures(decided)} on ${topic}${t ? `: ${t}` : ''}.`
    return `${stateName} has ${measures(d.total)} on ${topic} in the record; the results are not loaded yet.`
  }
  const states = `${fmt(d.states_with_measures)} ${d.states_with_measures === 1 ? 'state' : 'states'}`
  const next = c.upcoming > 0 ? ` ${measures(c.upcoming)} ${c.upcoming === 1 ? 'is' : 'are'} on the ballot next.` : ''
  if (decided > 0) return `Voters in ${states} decided ${measures(decided)} on ${topic}${t ? `: ${t}` : ''}.${next}`
  return `${measures(d.total)} on ${topic} in ${states}.${next}`
}

/** The ballot's own name for the measure ("Proposition 36"); null when the source cell holds an id number or a date. */
export function ballotLabel(m: BallotMeasure): string | null {
  const v = (m.ballot_label ?? '').trim()
  if (!v || /^\d+$/.test(v) || /^\d{1,2}\/\d{1,2}\/\d{2,4}$/.test(v)) return null
  return v
}
