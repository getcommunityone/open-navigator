// Records here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { Moment } from '../api/reelMap'
import { bubbleSize, byOfficial, byPlace, byState, byTheme, clipsHeld, initials, moments, readMapTab, themesTitle } from './reelMap'

const m = (id: string, over: Partial<Moment> = {}): Moment => ({
  reel_id: id, kind: 'decision' as const, event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube' as const, start_seconds: 10, end_seconds: 50, headline: `Item ${id}`, officials: [], ...over,
})
const at = (label: string, latitude: number | null = null, longitude: number | null = null) => ({ place: { label, latitude, longitude, location_is_approximate: false } })

describe('the open tab', () => {
  it('is closed without ?map=, and opens on Map for a value it doesn’t know', () => {
    expect([null, 'officials', 'timeline', '', 'votes'].map(readMapTab)).toEqual([null, 'officials', 'timeline', 'map', 'map'])
  })
})

describe('moments by place', () => {
  it('numbers one pin for each point, and never pins an address without coordinates', () => {
    const { pins, unmapped, others } = byPlace([
      m('a', at('20 Test St', 42.5, -71)), m('b'), m('c', at('9 Far Rd')), m('d', at('1 Test Ave', 42.6, -71.1)), m('e', at('20 Test Street', 42.5, -71)),
    ])
    expect(pins.map((p) => [p.n, p.label, p.moments.map((x) => x.event_decision_id)])).toEqual([[1, '20 Test St', ['a', 'e']], [2, '1 Test Ave', ['d']]])
    expect([unmapped, others].map((l) => l.map((x) => x.event_decision_id))).toEqual([['c'], ['b']])
  })
})

describe('moments by official', () => {
  it('lists each once with their moments: people first, then offices with no name, most named first', () => {
    const [ann, mayor, member] = [{ name: 'Ann Test', role: 'Council member', heard: true }, { name: null, role: 'Mayor', heard: false }, { role: 'Council member', heard: false }]
    const people = byOfficial([m('a', { officials: [mayor, member] }), m('b', { officials: [ann, member] }), m('c')])
    expect(people.map((p) => [p.name, p.role, p.heard, p.moments.length])).toEqual([['Ann Test', 'Council member', true, 1], [null, 'Council member', false, 2], [null, 'Mayor', false, 1]])
  })
  it('makes initials from the first and last name', () => {
    expect(['Ann B. Test', 'Test', 'Bo Test Jr.', 'Ángel Óscar', ''].map(initials)).toEqual(['AT', 'T', 'BT', 'ÁÓ', ''])
  })
})

describe('moments by theme', () => {
  it('counts each theme, most first, and leaves out a clip with none', () => {
    const themes = byTheme([m('a', { theme: 'Zoning and Land Use' }), m('b', { theme: 'Parks' }), m('c', { theme: 'Zoning and Land Use' }), m('d', { theme: null }), m('e', { theme: '__unthemed__' })])
    expect(themes.map((t) => [t.theme, t.label, t.moments.length])).toEqual([['Zoning and Land Use', 'Zoning and land use', 2], ['Parks', 'Parks', 1]])
  })
  it('names a leader only when there is one', () => {
    const t = (label: string, count: number) => ({ label, count })
    expect(themesTitle([t('Parks', 3), t('Housing', 1)], 5)).toBe('Parks has the most: 3 of 5 decisions')
    expect(themesTitle([t('Parks', 2), t('Housing', 2)], 5)).toBe('2 topics in 5 decisions')
    expect(themesTitle([t('Parks', 1)], 1)).toBe('Parks: 1 decision')
    expect(themesTitle([], 5)).toBe('No topics on record')
  })
  it('sizes a circle by its area, never smaller than a finger needs', () => {
    expect([bubbleSize(4, 4), bubbleSize(1, 4), bubbleSize(1, 400), bubbleSize(0, 0)]).toEqual([104, 52, 48, 48])
  })
})

it('counts in words', () => {
  expect([moments(1), moments(2325)]).toEqual(['1 moment', '2,325 moments'])
})

it('adds a state’s places up, and leaves out a place with no state on record (#5589)', () => {
  const town = (state_code: string | null, state: string | null, n: number) => ({ state_code, state, moments: n })
  expect(byState([town('GA', 'Georgia', 7), town('AL', 'Alabama', 106), town(null, null, 3), town('AL', 'Alabama', 399)])).toEqual([
    { code: 'AL', name: 'Alabama', count: 505 },
    { code: 'GA', name: 'Georgia', count: 7 },
  ])
})

it('says how many clips, from how many meetings, and of which months (#5710)', () => {
  const held = { total: 1163, meetings: 99, first_date: '2025-01-27', latest_date: '2026-12-16' }
  expect(clipsHeld(held)).toBe('1,163 clips from 99 meetings, Jan 2025 to Dec 2026')
  expect(clipsHeld({ total: 1, meetings: 1, first_date: '2026-12-01', latest_date: '2026-12-16' })).toBe('1 clip from 1 meeting, Dec 2026')
  expect(clipsHeld({ total: 2, meetings: 1, first_date: null, latest_date: null })).toBe('2 clips from 1 meeting')
})
