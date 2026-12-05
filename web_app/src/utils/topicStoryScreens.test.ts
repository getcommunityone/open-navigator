import { describe, expect, it } from 'vitest'
import { droppedNote, planTopicScreens } from './topicStoryScreens'

describe('planTopicScreens (#1224)', () => {
  it('keeps every screen while its data loads, Overview first and Recap last', () => {
    const { screens, dropped } = planTopicScreens({})
    expect(screens.map((s) => s.id)).toEqual(['overview', 'upcoming', 'nonprofits', 'outcomes', 'timeline', 'positions', 'bills', 'actions', 'companies', 'said', 'decided', 'next-steps', 'recap'])
    expect(dropped).toEqual([])
  })
  it('drops an empty screen with a reason and an absent one silently; a failed one stays', () => {
    const { screens, dropped } = planTopicScreens({ timeline: 'ready', positions: 'empty', bills: 'ready', actions: 'empty', companies: 'absent', said: 'error', decided: 'empty' })
    expect(screens.map((s) => s.id)).toEqual(['overview', 'upcoming', 'nonprofits', 'outcomes', 'timeline', 'bills', 'said', 'next-steps', 'recap'])
    expect(dropped.map((d) => d.id)).toEqual(['positions', 'actions', 'decided'])
    expect(droppedNote(dropped, 'Ohio')).toBe(
      "Not in this story for Ohio: who spoke (the public's position isn't on record yet); votes by local bodies (none in the meetings read); decisions (none on record).",
    )
  })
  it('drops Coming up, Nonprofits and What happened when they are empty, and an all-green screen the same way (#1509)', () => {
    const { screens, dropped } = planTopicScreens({
      upcoming: 'empty',
      nonprofits: 'empty',
      outcomes: 'empty',
      positions: 'uniform',
      bills: 'uniform',
    })
    expect(screens.map((s) => s.id)).not.toContain('upcoming')
    expect(screens.map((s) => s.id)).not.toContain('nonprofits')
    expect(screens.map((s) => s.id)).not.toContain('outcomes')
    expect(dropped.map((d) => [d.id, d.kind])).toEqual([
      ['upcoming', 'missing'],
      ['nonprofits', 'missing'],
      ['outcomes', 'missing'],
      ['positions', 'uniform'],
      ['bills', 'uniform'],
    ])
    expect(dropped.find((d) => d.id === 'positions')?.why).toContain('all green')
  })
  it('says nothing when no screen dropped', () => {
    expect(droppedNote([], 'National')).toBeNull()
  })
})
