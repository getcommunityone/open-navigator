import { describe, expect, it } from 'vitest'
import type { Conference, TopicConferencesResponse } from '../api/topicConferences'
import { conferenceCities, conferenceDates, conferencesAvailability, conferencesHeadline } from './topicConferences'

const c = (o: Partial<Conference> = {}): Conference => ({
  conference_id: 'c1', conference_name: 'RTFH Conference on Homelessness', organizer_name: 'RTFH', start_date: '2026-12-09',
  end_date: '2026-12-10', venue_name: 'Hilton', city: 'San Diego', state_code: 'CA', state: 'California', scope: 'state',
  latitude: 32.7, longitude: -117.2, website_url: 'https://www.rtfhsd.org/', source_url: 'https://cocalliance.org/conferences/',
  source_name: 'CoC Alliance', ...o,
})
const resp = (conferences: Conference[], o: Partial<TopicConferencesResponse> = {}): TopicConferencesResponse => ({
  topic_id: 100018, topic_slug: 'homelessness-and-shelters', state_code: null, state: null, available: true,
  total: conferences.length, unmapped: [], conferences, source_name: 'CoC Alliance',
  source_url: 'https://cocalliance.org/conferences/', last_updated: '2026-12-06T18:31:08-06:00', ...o,
})

describe('conferencesAvailability', () => {
  it('drops the screen when the topic has no upcoming conference', () => {
    expect(conferencesAvailability('loading')).toBe('loading')
    expect(conferencesAvailability('ready', resp([]))).toBe('empty')
    expect(conferencesAvailability('ready', resp([c()], { available: false }))).toBe('empty')
    expect(conferencesAvailability('ready', resp([c()]))).toBe('ready')
  })
})

describe('conferenceDates', () => {
  it('says one day, a span in a month, and a span across months', () => {
    expect(conferenceDates(c({ start_date: '2026-12-08', end_date: '2026-12-08' }))).toBe('Dec 8, 2026')
    expect(conferenceDates(c())).toBe('Dec 9 to 10, 2026')
    expect(conferenceDates(c({ start_date: '2027-08-30', end_date: '2027-09-01' }))).toBe('Aug 30 to Sep 1, 2027')
    expect(conferenceDates(c({ start_date: null, end_date: null }))).toBe('Date not set')
  })
})

describe('conferenceCities', () => {
  it('groups mapped conferences by city, one pin each', () => {
    const pins = conferenceCities([c(), c({ conference_id: 'c2' }), c({ conference_id: 'c3', city: 'Melville', state_code: 'NY', latitude: 40.8, longitude: -73.4 }), c({ conference_id: 'c4', latitude: null, longitude: null })])
    expect(pins.map((p) => [p.label, p.conferences.length])).toEqual([['San Diego, CA', 2], ['Melville, NY', 1]])
  })
})

describe('conferencesHeadline', () => {
  it('national and state wording, with the next one', () => {
    const d = resp([c(), c({ conference_id: 'c2', city: 'Washington', state_code: 'DC', scope: 'national' })])
    expect(conferencesHeadline(d, null)).toBe('2 homelessness and housing conferences are coming up, the next on Dec 9, 2026 in San Diego, CA.')
    expect(conferencesHeadline(resp([c()]), 'California')).toBe(
      '1 homelessness and housing conference is coming up in California or nationally, the next on Dec 9, 2026 in San Diego, CA.',
    )
  })
})
