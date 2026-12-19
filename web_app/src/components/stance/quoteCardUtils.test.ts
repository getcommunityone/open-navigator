import { describe, expect, it } from 'vitest'
import { aiSummary, archiveMediaSrc, dateBesideTitle, isArchiveAudioOnly, playLabel, quoteDate, resolveVideoId, safeArchiveMediaUrl, scopedMeetingHref, stanceReason, startFromUrl, titleHasDate } from './quoteCardUtils'

describe('resolveVideoId (#1108)', () => {
  it('keeps a given id', () => {
    expect(resolveVideoId('7VghnjHd_1w', 'https://example.gov/x')).toBe('7VghnjHd_1w')
  })
  it('derives the id from the first YouTube URL', () => {
    expect(resolveVideoId(null, null, 'https://example.gov/a.pdf', 'https://www.youtube.com/watch?v=7VghnjHd_1w&t=60s')).toBe('7VghnjHd_1w')
    expect(resolveVideoId(undefined, 'https://youtu.be/7VghnjHd_1w?t=12')).toBe('7VghnjHd_1w')
  })
  it('is null with no YouTube recording', () => {
    expect(resolveVideoId(null, 'https://example.gov/a.pdf', null)).toBeNull()
    expect(resolveVideoId('bad')).toBeNull()
  })
})

describe('startFromUrl', () => {
  it('reads t= in seconds or h/m/s', () => {
    expect(startFromUrl('https://www.youtube.com/watch?v=7VghnjHd_1w&t=7747s')).toBe(7747)
    expect(startFromUrl('https://youtu.be/7VghnjHd_1w?t=12')).toBe(12)
    expect(startFromUrl('https://www.youtube.com/watch?v=7VghnjHd_1w&t=1h2m5s')).toBe(3725)
  })
  it('is null without one', () => {
    expect(startFromUrl('https://www.youtube.com/watch?v=7VghnjHd_1w')).toBeNull()
    expect(startFromUrl(null)).toBeNull()
    expect(startFromUrl('nope')).toBeNull()
  })
})

describe('playLabel', () => {
  it('names the moment when known', () => {
    expect(playLabel(247)).toBe('Hear it at 4:07')
    expect(playLabel(3725)).toBe('Hear it at 1:02:05')
  })
  it('says Play recording without one', () => {
    expect(playLabel(null)).toBe('Play recording')
    expect(playLabel(0)).toBe('Play recording')
  })
})

describe('quoteDate', () => {
  it('formats an ISO date', () => {
    expect(quoteDate('2026-05-07')).toBe('May 7, 2026')
    expect(quoteDate('2026-05-07T19:00:00Z')).toBe('May 7, 2026')
  })
  it('is null when missing', () => {
    expect(quoteDate(null)).toBeNull()
    expect(quoteDate('garbage')).toBeNull()
  })
})

describe('titleHasDate / dateBesideTitle (#2979)', () => {
  it('finds the date in a title in its common written forms', () => {
    for (const title of [
      'Tuscaloosa Projects Committee Meeting - Apr 21, 2026',
      'Council meeting April 21st, 2026',
      'Work session Apr. 21 2026',
      'Commission 21 April 2026',
      'Regular Meeting 4/21/2026',
      'Regular Meeting 04-21-26',
      '2026-04-21 Board of Supervisors',
      'Board 2026.04.21',
    ])
      expect(titleHasDate(title, '2026-04-21'), title).toBe(true)
  })
  it('does not match another day, month or year, or a title with no date', () => {
    for (const title of [
      'City Council',
      'Projects Committee Meeting - Apr 2, 2026',
      'Projects Committee Meeting - Apr 21, 2025',
      'Projects Committee Meeting - May 21, 2026',
      'Regular Meeting 4/2/2026',
      'Regular Meeting 14/21/2026',
      'Regular Meeting 4/21/20261',
    ])
      expect(titleHasDate(title, '2026-04-21'), title).toBe(false)
    expect(titleHasDate('Apr 2, 2026', '2026-04-21')).toBe(false)
    expect(titleHasDate('Council Sept 9, 2026', '2026-09-09')).toBe(true)
  })
  it('is false when the title or the date is missing', () => {
    expect(titleHasDate(null, '2026-04-21')).toBe(false)
    expect(titleHasDate('Meeting - Apr 21, 2026', null)).toBe(false)
    expect(titleHasDate('Meeting - Apr 21, 2026', 'garbage')).toBe(false)
  })
  it('drops the date only when the title already holds it', () => {
    expect(dateBesideTitle('2026-04-21', 'Tuscaloosa Projects Committee Meeting - Apr 21, 2026')).toBeNull()
    expect(dateBesideTitle('2026-04-21T18:00:00Z', 'Meeting 4/21/2026')).toBeNull()
    expect(dateBesideTitle('2026-04-21', 'City Council')).toBe('Apr 21, 2026')
    expect(dateBesideTitle('2026-04-21', null)).toBe('Apr 21, 2026')
    expect(dateBesideTitle(null, 'City Council')).toBeNull()
  })
})

describe('aiSummary (#1124)', () => {
  it('trims and collapses spaces; empty is null', () => {
    expect(aiSummary('  The board\n met.  ')).toBe('The board met.')
    expect(aiSummary('   ')).toBeNull()
    expect(aiSummary(null)).toBeNull()
  })
})

describe('scopedMeetingHref (#1124)', () => {
  it('carries the story scope into the meeting page link', () => {
    expect(scopedMeetingHref('/meetings/12', { state: 'GA' })).toBe('/meetings/12?state=GA')
    expect(scopedMeetingHref('/meetings/12', { state: 'GA', city: 'DeKalb County' })).toBe('/meetings/12?state=GA&city=DeKalb+County')
    expect(scopedMeetingHref('/meetings/12', {})).toBe('/meetings/12')
    expect(scopedMeetingHref('/meetings/12?t=30', { state: 'GA' })).toBe('/meetings/12?t=30&state=GA')
  })
  it('gives null with no route, or a route outside the app', () => {
    expect(scopedMeetingHref(null, { state: 'GA' })).toBeNull()
    expect(scopedMeetingHref('https://example.com/x', { state: 'GA' })).toBeNull()
    expect(scopedMeetingHref('//example.com/x')).toBeNull()
    expect(scopedMeetingHref('javascript:alert(1)')).toBeNull()
  })
})

describe('archive.org media helpers (#3064)', () => {
  it('accepts only https://archive.org/ URLs', () => {
    expect(safeArchiveMediaUrl('https://archive.org/download/op-test/clip.mp4')).toBe('https://archive.org/download/op-test/clip.mp4')
    expect(safeArchiveMediaUrl('  https://archive.org/download/op-test/clip.mp3  ')).toBe('https://archive.org/download/op-test/clip.mp3')
    expect(safeArchiveMediaUrl('http://archive.org/download/op-test/clip.mp4')).toBeNull()
    expect(safeArchiveMediaUrl('https://archive.org.evil.example/download/x.mp4')).toBeNull()
    expect(safeArchiveMediaUrl('https://example.com/clip.mp4')).toBeNull()
    expect(safeArchiveMediaUrl('javascript:alert(1)')).toBeNull()
    expect(safeArchiveMediaUrl(null)).toBeNull()
  })
  it('appends #t= seconds only for positive finite numbers', () => {
    expect(archiveMediaSrc('https://archive.org/download/op-test/clip.mp4', 95.8)).toBe('https://archive.org/download/op-test/clip.mp4#t=95')
    expect(archiveMediaSrc('https://archive.org/download/op-test/clip.mp4#t=5', 12)).toBe('https://archive.org/download/op-test/clip.mp4#t=12')
    expect(archiveMediaSrc('https://archive.org/download/op-test/clip.mp4', 0)).toBe('https://archive.org/download/op-test/clip.mp4')
    expect(archiveMediaSrc('https://archive.org/download/op-test/clip.mp4', -4)).toBe('https://archive.org/download/op-test/clip.mp4')
    expect(archiveMediaSrc('https://archive.org/download/op-test/clip.mp4', null)).toBe('https://archive.org/download/op-test/clip.mp4')
    expect(archiveMediaSrc('http://archive.org/download/op-test/clip.mp4', 12)).toBeNull()
  })
  it('distinguishes audio-only files from video containers', () => {
    expect(isArchiveAudioOnly('https://archive.org/download/op-test/clip.mp3')).toBe(true)
    expect(isArchiveAudioOnly('https://archive.org/download/op-test/clip.m4a#t=20')).toBe(true)
    expect(isArchiveAudioOnly('https://archive.org/download/op-test/clip.mp4')).toBe(false)
    expect(isArchiveAudioOnly('https://other.example/clip.mp3')).toBe(false)
  })
})

describe('stanceReason (#2457)', () => {
  it('pairs a for/against side with the words, tidied only for whitespace', () => {
    expect(stanceReason('against', '  no  more ')).toEqual({ lead: 'Against, because:', words: 'no more' })
    expect(stanceReason('for', 'yes')).toEqual({ lead: 'For, because:', words: 'yes' })
  })
  it('is null without a side that has a reason, or without words', () => {
    expect(stanceReason(null, 'words')).toBeNull()
    expect(stanceReason('question', 'words')).toBeNull()
    expect(stanceReason('neutral', 'words')).toBeNull()
    expect(stanceReason('for', '')).toBeNull()
    expect(stanceReason('against', undefined)).toBeNull()
  })
})
