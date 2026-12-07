import { describe, expect, it } from 'vitest'
import type { LocalGroup, TopicLocalGroupsResponse } from '../api/topicLocalGroups'
import {
  groupsByState,
  linkKindLabel,
  localGroupsAvailability,
  localGroupsEmptyText,
  localGroupsFallbackNote,
  localGroupsScopeLabel,
} from './topicLocalGroups'

const g = (o: Partial<LocalGroup> = {}): LocalGroup => ({
  group_id: 'g1', name: 'Example Group A', area: 'Exampleville', state_code: 'AL', state: 'Alabama', country: 'US',
  website_url: 'https://example.org/group-a', link_kind: 'website', description: null, ...o,
})
const resp = (groups: LocalGroup[], o: Partial<TopicLocalGroupsResponse> = {}): TopicLocalGroupsResponse => ({
  topic_slug: 'license-plate-readers', available: true, scope: 'national', state_code: null, state: null, city: null,
  total: groups.length, groups, source_name: 'DeFlock', source_url: 'https://deflock.org/groups',
  note: 'These groups are independently run and are not affiliated with DeFlock.', last_updated: null, ...o,
})

describe('localGroupsAvailability', () => {
  it('is absent on every other story and when the list is not published', () => {
    expect(localGroupsAvailability('data-centers', 'ready', resp([g()]))).toBe('absent')
    expect(localGroupsAvailability('license-plate-readers', 'ready', resp([g()], { available: false }))).toBe('absent')
  })
  it('keeps the screen for a place with no group, so it can say so', () => {
    expect(localGroupsAvailability('license-plate-readers', 'loading')).toBe('loading')
    expect(localGroupsAvailability('license-plate-readers', 'error')).toBe('error')
    expect(localGroupsAvailability('license-plate-readers', 'ready', resp([]))).toBe('ready')
  })
})

describe('scope wording', () => {
  it('names the place the list holds', () => {
    expect(localGroupsScopeLabel(resp([g()]))).toBe('across the U.S.')
    expect(localGroupsScopeLabel(resp([g()], { scope: 'state', state: 'Alabama' }))).toBe('in Alabama')
    expect(localGroupsScopeLabel(resp([g()], { scope: 'city', state: 'Alabama', city: 'Birmingham' }))).toBe('in Birmingham, Alabama')
  })
  it('says plainly when the city fell back to its state', () => {
    const d = resp([g()], { scope: 'state', state: 'Alabama', city: 'Mobile' })
    expect(localGroupsScopeLabel(d)).toBe('in Alabama')
    expect(localGroupsFallbackNote(d)).toBe('No group is listed for Mobile, Alabama; showing the groups in Alabama.')
    expect(localGroupsFallbackNote(resp([g()], { scope: 'city', state: 'Alabama', city: 'Birmingham' }))).toBeNull()
    expect(localGroupsFallbackNote(resp([g()], { scope: 'state', state: 'Alabama' }))).toBeNull()
  })
  it('the empty text names the asked place', () => {
    expect(localGroupsEmptyText({ scope: 'national', city: null, state: null })).toBe('No local group is listed for the U.S. yet.')
    expect(localGroupsEmptyText({ scope: 'state', city: null, state: 'Alabama' })).toBe('No local group is listed for Alabama yet.')
    expect(localGroupsEmptyText({ scope: 'city', city: 'Mobile', state: 'Alabama' })).toBe('No local group is listed for Mobile, Alabama yet.')
    // A city that fell back to an empty state names the state, as the scope label does.
    expect(localGroupsEmptyText({ scope: 'state', city: 'Mobile', state: 'Alabama' })).toBe('No local group is listed for Alabama yet.')
  })
})

describe('linkKindLabel and groupsByState', () => {
  it('labels the link by kind', () => {
    expect(linkKindLabel('instagram')).toBe('Instagram')
    expect(linkKindLabel('x')).toBe('X')
    expect(linkKindLabel(null)).toBe('Website')
    expect(linkKindLabel('mastodon')).toBe('Website')
  })
  it('groups by state in the order given, regions as shown', () => {
    const sections = groupsByState([g(), g({ group_id: 'g2', name: 'B' }), g({ group_id: 'g3', name: 'D', state: 'Canada - Ontario', state_code: null, country: 'Canada' })])
    expect(sections.map((s) => [s.label, s.groups.length])).toEqual([['Alabama', 2], ['Canada - Ontario', 1]])
  })
})
