// @vitest-environment node
// The town lookup's answers, shared by "Find your town" and the search box at the top of home (#5484). Test stand-ins only.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../hooks/usePlacePick', () => ({ usePlacePick: () => () => {} }))
vi.mock('../ZipSplitQuestions', () => ({
  default: (p: { zip: string; questions: { layer: string }[] }) => <div data-split={p.zip} data-layers={p.questions.map((q) => q.layer).join(',')} />,
}))

import { runTownLookup, TownAnswerView, townProblem, type TownPhase, type useTownFinder } from './FindMyTown'

type Finder = ReturnType<typeof useTownFinder>
const finder = (phase: TownPhase): Finder => ({ phase, answers: {}, look: () => Promise.resolve(true), open: () => {}, reset: () => {}, answer: () => {} })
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

describe('one lookup', () => {
  const calls = () => {
    const seen: string[] = []
    return {
      seen,
      on: (current: () => boolean) => ({
        current,
        found: (l: { city: string }) => void seen.push(`found:${l.city}`),
        answer: (a: { kind: string }) => void seen.push(`answer:${a.kind}`),
        failed: () => void seen.push('failed'),
      }),
    }
  }
  const yes = () => true

  it('opens the one town a ZIP is in', async () => {
    const c = calls()
    await runTownLookup('00001', c.on(yes), async () => ({ kind: 'found', loc: loc('Testville') }))
    expect(c.seen).toEqual(['found:Testville'])
  })

  it('hands back choices, a split ZIP’s questions, or nothing found, without opening a town', async () => {
    for (const kind of ['choose', 'ask', 'none'] as const) {
      const c = calls()
      await runTownLookup('00001', c.on(yes), async () => ({ kind, choices: [] }) as never)
      expect(c.seen).toEqual([`answer:${kind}`])
    }
  })

  it('says it failed when the lookup throws', async () => {
    const c = calls()
    await runTownLookup('00001', c.on(yes), async () => { throw new Error('down') })
    expect(c.seen).toEqual(['failed'])
  })

  it('does nothing with an answer that comes after the reader left or asked again', async () => {
    // The answer arrives late: by then the box is gone, or a newer lookup has started.
    let current = true
    const late = calls()
    const pending = runTownLookup('00001', late.on(() => current), async () => {
      await Promise.resolve()
      return { kind: 'found', loc: loc('Testville') }
    })
    current = false
    await pending
    expect(late.seen).toEqual([])

    const failedLate = calls()
    await runTownLookup('00001', failedLate.on(() => false), async () => { throw new Error('down') })
    expect(failedLate.seen).toEqual([])
  })

  it('looks up the text it was given', async () => {
    const asked: string[] = []
    await runTownLookup('35401', calls().on(yes), async (text) => { asked.push(text); return { kind: 'none' } })
    expect(asked).toEqual(['35401'])
  })
})
