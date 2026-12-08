import { describe, expect, it } from 'vitest'
import { movingVideo, youtubeStart } from './movingVideo'

describe('movingVideo (#2462)', () => {
  it('opens a YouTube recording in the preview at its t= time', () => {
    const v = movingVideo(
      { source_url: 'https://www.youtube.com/watch?v=9Z82kOV1AJM&t=97s', jurisdiction_name: 'Tuscaloosa', state: 'Alabama', title: 'Council', evidence_passage: 'move <mark>homeless</mark> funds' },
      'Nov 17, 2026',
    )
    expect(v).toMatchObject({ videoId: '9Z82kOV1AJM', start: 97, place: 'Tuscaloosa, Alabama', title: 'Council', quote: 'move homeless funds', date: 'Nov 17, 2026' })
  })
  it('keeps any other link as an outside link (no preview)', () => {
    expect(movingVideo({ source_url: 'https://tuscaloosa.granicus.com/player/clip/1' }, '')).toBeNull()
    expect(movingVideo({ source_url: null }, '')).toBeNull()
  })
  it('reads t= as seconds or h/m/s', () => {
    expect(youtubeStart('https://youtu.be/9Z82kOV1AJM?t=90')).toBe(90)
    expect(youtubeStart('https://www.youtube.com/watch?v=9Z82kOV1AJM&t=1m30s')).toBe(90)
    expect(youtubeStart('https://www.youtube.com/watch?v=9Z82kOV1AJM')).toBeNull()
  })
})
