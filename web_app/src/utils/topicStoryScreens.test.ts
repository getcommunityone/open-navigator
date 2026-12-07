import { describe, expect, it } from 'vitest'
import { droppedNote, planTopicScreens } from './topicStoryScreens'

describe('planTopicScreens (#1224)', () => {
  it('keeps every screen while its data loads, Overview first and Recap last', () => {
    const { screens, dropped } = planTopicScreens({})
    expect(screens.map((s) => s.id)).toEqual(['overview', 'moving', 'upcoming', 'conferences', 'nonprofits', 'groups', 'outcomes', 'timeline', 'positions', 'bills', 'ballot', 'actions', 'companies', 'said', 'decided', 'next-steps', 'recap'])
    expect(dropped).toEqual([])
  })
  it('drops an empty screen with a reason and an absent one silently; a failed one stays', () => {
    const { screens, dropped } = planTopicScreens({ timeline: 'ready', positions: 'empty', bills: 'ready', ballot: 'ready', actions: 'empty', companies: 'absent', said: 'error', decided: 'empty' })
    expect(screens.map((s) => s.id)).toEqual(['overview', 'moving', 'upcoming', 'conferences', 'nonprofits', 'groups', 'outcomes', 'timeline', 'bills', 'ballot', 'said', 'next-steps', 'recap'])
    expect(dropped.map((d) => d.id)).toEqual(['positions', 'actions', 'decided'])
    expect(droppedNote(dropped, 'Ohio')).toBe(
      "Not in this story for Ohio: who spoke (the public's position isn't on record yet); votes by local bodies (none in the meetings read); decisions (none on record).",
    )
  })
  it('drops Conferences when the topic has none upcoming (#2189)', () => {
    const { screens, dropped } = planTopicScreens({ conferences: 'empty' })
    expect(screens.map((s) => s.id)).not.toContain('conferences')
    expect(droppedNote(dropped, 'Ohio')).toBe('Not in this story for Ohio: conferences (none upcoming on this topic).')
  })
  it('keeps Local groups only where the story has them (#2235)', () => {
    expect(planTopicScreens({ groups: 'ready' }).screens.map((s) => s.id)).toContain('groups')
    const { screens, dropped } = planTopicScreens({ groups: 'absent' })
    expect(screens.map((s) => s.id)).not.toContain('groups')
    expect(dropped).toEqual([])
  })
  it("drops Where it's moving when nothing came up in the window (#2182)", () => {
    const { screens, dropped } = planTopicScreens({ moving: 'empty' })
    expect(screens.map((s) => s.id)).not.toContain('moving')
    expect(droppedNote(dropped, 'Ohio')).toBe('Not in this story for Ohio: where it is moving (no meeting on it in the last weeks).')
  })
  it('drops Voters decided when the scope has no ballot measure on the topic (#2105)', () => {
    const { screens, dropped } = planTopicScreens({ ballot: 'empty' })
    expect(screens.map((s) => s.id)).not.toContain('ballot')
    expect(droppedNote(dropped, 'Ohio')).toBe('Not in this story for Ohio: statewide ballot measures (none tied to this topic in the NCSL database).')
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
