// @vitest-environment node
// The town lookup's answers, shared by "Find your town" and the search box at the top of home (#5484). Test stand-ins only.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../hooks/usePlacePick', () => ({ usePlacePick: () => () => {} }))
vi.mock('../ZipSplitQuestions', () => ({
  default: (p: { zip: string; questions: { layer: string }[] }) => <div data-split={p.zip} data-layers={p.questions.map((q) => q.layer).join(',')} />,
}))

import { TownAnswerView, townProblem, type TownPhase, type useTownFinder } from './FindMyTown'

type Finder = ReturnType<typeof useTownFinder>
const finder = (phase: TownPhase): Finder => ({ phase, answers: {}, look: () => Promise.resolve(), open: () => {}, reset: () => {}, answer: () => {} })
const draw = (phase: TownPhase) => renderToStaticMarkup(<TownAnswerView id="t" finder={finder(phase)} />)
const loc = (city: string, county = 'Test County') => ({ state: 'AL', county, city })

describe('what a lookup says went wrong', () => {
  it('says nothing while idle, looking or holding choices', () => {
    for (const phase of [{ step: 'idle' }, { step: 'looking' }] as TownPhase[]) expect(townProblem(phase, true)).toBeNull()
    expect(townProblem({ step: 'answer', answer: { kind: 'choose', choices: [] } }, true)).toBeNull()
  })
  it('says the lookup failed', () => {
    expect(townProblem({ step: 'failed' }, true)).toBe('We couldn’t look that up right now. Please try again.')
  })
  it('says a ZIP, or a name, was not found, and what to try', () => {
    const none: TownPhase = { step: 'answer', answer: { kind: 'none' } }
    expect(townProblem(none, true)).toBe('We couldn’t find that ZIP code. Try your city and state instead.')
    expect(townProblem(none, false)).toBe('We couldn’t find that place. Try a city and state, like “Tuscaloosa, AL”.')
  })
})

describe('the choices a lookup came back with', () => {
  it('draws nothing until there is an answer with choices', () => {
    for (const phase of [{ step: 'idle' }, { step: 'looking' }, { step: 'failed' }, { step: 'answer', answer: { kind: 'none' } }] as TownPhase[]) {
      expect(draw(phase)).toBe('')
    }
  })

  it('offers each town a ZIP can be in as a button at least 44 px tall, under the question', () => {
    const html = draw({
      step: 'answer',
      answer: { kind: 'choose', zip: '00001', choices: [{ label: 'Testville, AL', loc: loc('Testville') }, { label: 'Otherton, AL', loc: loc('Otherton') }] },
    })
    expect(html).toContain('ZIP code 00001 can cover more than one place. Which one is home?')
    expect(html.split('<button').length - 1).toBe(2)
    expect(html.split('min-h-[44px]').length - 1).toBe(2)
    expect(html).toContain('Not listed? Search by city or county instead.')
    expect(html).toContain('role="group" aria-labelledby="t-which"')
  })

  it('asks which one for a name that fits several towns', () => {
    const html = draw({ step: 'answer', answer: { kind: 'choose', choices: [{ label: 'Testville, AL', loc: loc('Testville') }, { label: 'Testville, GA', loc: { ...loc('Testville'), state: 'GA' } }] } })
    expect(html).toContain('Which one is yours?')
    expect(html).not.toContain('Not listed?')
  })

  it('is honest about a ZIP with no city we know', () => {
    const html = draw({ step: 'answer', answer: { kind: 'choose', zip: '00002', choices: [{ label: 'Outside a city, in Test County', loc: loc('') }] } })
    expect(html).toContain('We don’t know which city ZIP code 00002 is in.')
  })

  it('asks a split ZIP’s questions', () => {
    const lookup = { available: true, zip: '00003', questions: [{ layer: 'place', choices: [] }], resolved: [] } as unknown as Extract<Extract<TownPhase, { step: 'answer' }>['answer'], { kind: 'ask' }>['lookup']
    const html = draw({ step: 'answer', answer: { kind: 'ask', zip: '00003', lookup } })
    expect(html).toContain('data-split="00003"')
    expect(html).toContain('data-layers="place"')
  })
})
