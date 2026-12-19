import { describe, expect, it } from 'vitest'
import { STORIES } from './dataStory'
import { topicStateQuotes } from './topicStateQuotes'

// #2042: the Data Center Story's maps read the v4 readings of the data-centers topic through the same routes as TopicStory.
describe('Data Center Story wiring', () => {
  it('names the curated topic its maps read', () => {
    expect(STORIES['data-centers']!.topicId).toBe(100001)
  })
  it('quotes only real excerpts, by state, in the topic story shape', () => {
    const q = topicStateQuotes(
      [
        { state_code: 'VA', jurisdiction_name: 'Loudoun County', excerpt: 'a <mark>data center</mark> here', date: '2026-01-02', title: 'Board', public_stance: 'against' },
        { state_code: 'VA', excerpt: null },
        { state_code: null, excerpt: 'x' },
      ] as never,
      'data-centers',
      'data centers',
    )
    expect([...q.keys()]).toEqual(['VA'])
    expect(q.get('VA')).toHaveLength(1)
    expect(q.get('VA')![0]).toMatchObject({ place: 'Loudoun County, VA', text: 'a <mark>data center</mark> here' })
    expect(topicStateQuotes(undefined, 'data-centers', 'data centers').size).toBe(0)
  })
  // #2547: the quote's video starts where the topic comes up, when the captions are timed.
  it('carries the start time, or null without timings', () => {
    const q = topicStateQuotes(
      [
        { state_code: 'WA', excerpt: 'a <mark>shelter</mark>', video_url: 'https://www.youtube.com/watch?v=d31', video_id: 'd31', start_seconds: 4321.5 },
        { state_code: 'UT', excerpt: 'a <mark>shelter</mark>', video_url: 'https://www.youtube.com/watch?v=lz5', video_id: 'lz5' },
      ] as never,
      'homelessness-and-shelters',
      'shelters',
    )
    expect(q.get('WA')![0]!.startSeconds).toBe(4321.5)
    expect(q.get('UT')![0]!.startSeconds).toBeNull()
  })
  // #2725: an Open Publica quote plays its meeting's YouTube recording at the quote and keeps the citation page as its url.
  it('plays an Open Publica meeting\'s YouTube recording, keeping the openpublica.com citation', () => {
    const q = topicStateQuotes(
      [{ state_code: 'MD', excerpt: 'a <mark>shelter</mark>', video_url: 'https://www.openpublica.com/meetings/m1', video_id: 'openpublica:m1', youtube_id: '7VghnjHd_1w', start_seconds: 61 }] as never,
      'homelessness-and-shelters',
      'shelters',
    )
    expect(q.get('MD')![0]).toMatchObject({ videoId: '7VghnjHd_1w', url: 'https://www.openpublica.com/meetings/m1', startSeconds: 61 })
  })
  // #3500: a recording not on YouTube carries the API's real still; none means no image box.
  it('carries the API thumbnail for a non-YouTube recording, or null', () => {
    const q = topicStateQuotes(
      [
        { state_code: 'GA', excerpt: 'a <mark>shelter</mark>', video_id: 'openpublica:m1', thumbnail_url: 'https://op.example/m1.jpg' },
        { state_code: 'TX', excerpt: 'a <mark>shelter</mark>', video_id: 'openpublica:m2' },
      ] as never,
      'homelessness-and-shelters',
      'shelters',
    )
    expect(q.get('GA')![0]!.thumbnailUrl).toBe('https://op.example/m1.jpg')
    expect(q.get('TX')![0]!.thumbnailUrl).toBeNull()
  })
  // #3064: Open Publica passages without YouTube pass archive.org audio_url through for fallback playback.
  it('carries archive.org audio_url, or null', () => {
    const q = topicStateQuotes(
      [
        { state_code: 'GA', excerpt: 'a <mark>data center</mark>', video_id: 'openpublica:m1', audio_url: 'https://archive.org/download/op-m1/m1.mp4' },
        { state_code: 'TX', excerpt: 'a <mark>data center</mark>', video_id: 'openpublica:m2' },
      ] as never,
      'data-centers',
      'data centers',
    )
    expect(q.get('GA')![0]!.audioUrl).toBe('https://archive.org/download/op-m1/m1.mp4')
    expect(q.get('TX')![0]!.audioUrl).toBeNull()
  })
})
