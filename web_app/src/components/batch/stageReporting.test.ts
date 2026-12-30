import { describe, expect, it } from 'vitest'
import {
  format24hDelta,
  isOpenEndedAtCap,
  speakerSourceNote,
  stage24hSummary,
  STAGE_REPORTING,
  stageBacklogNote,
  DAILY_TRIGGER_SUMMARY,
} from './stageReporting'

describe('stageReporting', () => {
  it('defines trigger and expectation metadata for every stage', () => {
    for (const key of [
      'discover',
      'videos',
      'transcripts',
      'transcripts_diarized',
      'analyses_light',
      'reports_light',
      'analyses_full',
      'reports_full',
    ]) {
      expect(STAGE_REPORTING[key]).toBeDefined()
      expect(STAGE_REPORTING[key].triggerLabel.length).toBeGreaterThan(0)
      expect(STAGE_REPORTING[key].expectedNote.length).toBeGreaterThan(0)
    }
  })

  it('flags videos as open-ended when done equals total so UI avoids misleading 100%', () => {
    expect(isOpenEndedAtCap('videos', 584000, 584000)).toBe(true)
    expect(isOpenEndedAtCap('videos', 100, 200)).toBe(false)
    expect(isOpenEndedAtCap('transcripts', 376000, 376000)).toBe(false)
  })

  it('explains the gap between held videos and attempted transcripts', () => {
    const note = stageBacklogNote({
      stage: 'transcripts',
      done: 376000,
      total: 381000,
      running: false,
      videosDone: 584000,
    })
    expect(note).toContain('5k attempted left')
    expect(note).toContain('203k loaded videos not yet checked for captions')
  })

  it('reports remaining counts for analysis light when idle', () => {
    const note = stageBacklogNote({
      stage: 'analyses_light',
      done: 54000,
      total: 376000,
      running: false,
    })
    expect(note).toBe('322k transcripts waiting for a reading')
  })

  it('explains opt-in and sample stages plainly', () => {
    expect(
      stageBacklogNote({
        stage: 'transcripts_diarized',
        done: 1500,
        total: 376000,
        running: false,
      }),
    ).toBe('Each meeting counted once, from every source')
    expect(
      stageBacklogNote({
        stage: 'analyses_full',
        done: 0,
        total: 376000,
        running: false,
      }),
    ).toContain('Opt-in subset only')
  })

  it('formats 24h delta and percent change against prior count', () => {
    expect(format24hDelta(200, 1200, 'searched')).toBe('+200 searched (+20%) in 24h')
    expect(format24hDelta(0, 1000, 'analyses')).toBe('0 analyses (0%) in 24h')
    expect(format24hDelta(10, 50000, 'reports')).toBe('+10 reports (<0.1%) in 24h')
  })

  it('flags overdue scheduled stages and 24h errors as blocked', () => {
    const now = Date.parse('2026-12-25T05:00:00Z')
    const overdue = stage24hSummary({
      stage: 'transcripts',
      done: 376000,
      total: 381000,
      running: false,
      lastAtIso: '2026-12-23T20:00:00Z',
      nowMs: now,
    })
    expect(overdue.statusKind).toBe('blocked')
    expect(overdue.statusLabel).toContain('Overdue')

    const ranToday = stage24hSummary({
      stage: 'transcripts',
      done: 376000,
      total: 381000,
      running: false,
      lastAtIso: '2026-12-24T09:00:00Z',
      nowMs: now,
    })
    expect(ranToday.statusKind).toBe('ok')
    expect(ranToday.statusLabel).toContain('Ran in last 24h')

    const withErrors = stage24hSummary({
      stage: 'analyses_light',
      done: 54000,
      total: 376000,
      running: false,
      lastAtIso: '2026-12-25T04:00:00Z',
      nowMs: now,
      totals: {
        batches: 0,
        running: 0,
        states: 0,
        states_planned: 0,
        states_started: 0,
        states_completed: 0,
        processed_jurisdictions: 0,
        failed_jurisdictions: 0,
        remaining_jurisdictions: 0,
        videos_ok: 0,
        videos_fail: 0,
        videos_attempted: 0,
        files_transcripts: 0,
        files_transcripts_disk: 0,
        transcript_hours: 0,
        bronze_download_rows: 0,
        files_analysis: 0,
        files_reports: 0,
        files_analysis_recent: 120,
        files_analysis_errors_recent: 5,
      },
    })
    expect(withErrors.statusKind).toBe('blocked')
    expect(withErrors.statusLabel).toContain('5 errors')
    expect(withErrors.deltaLabel).toContain('+120 analyses')
  })

  it('shows real added_24h and discover_found_24h when returned by the API', () => {
    const now = Date.parse('2026-12-25T05:00:00Z')
    const disc = stage24hSummary({
      stage: 'discover',
      done: 24500,
      total: 91800,
      running: true,
      lastAtIso: '2026-12-25T04:59:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'discover',
        done: 10225,
        total: 91800,
        failed: 81575,
        last_at: '2026-12-25T04:59:00Z',
        searched_24h: 2880,
        discover_found_24h: 1,
      },
    })
    expect(disc.deltaLabel).toBe('+1 found w/ YouTube (<0.1%) in 24h (2.9k searched)')
    expect(disc.deltaLabel).not.toMatch(/\+\d+%/)

    const discZero = stage24hSummary({
      stage: 'discover',
      done: 24500,
      total: 91800,
      running: true,
      lastAtIso: '2026-12-25T04:59:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'discover',
        done: 10225,
        total: 91800,
        failed: 81575,
        last_at: '2026-12-25T04:59:00Z',
        searched_24h: 6700,
        site_checked_24h: 19900,
        discover_found_24h: 0,
      },
    })
    expect(discZero.deltaLabel).toBe('0 found w/ YouTube (0%) in 24h (6.7k searched · 19.9k site checks)')

    const discEffortOnly = stage24hSummary({
      stage: 'discover',
      done: 24500,
      total: 91800,
      running: true,
      lastAtIso: '2026-12-25T04:59:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'discover',
        done: 10225,
        total: 91800,
        failed: 81575,
        last_at: '2026-12-25T04:59:00Z',
        searched_24h: 6700,
      },
    })
    expect(discEffortOnly.deltaLabel).toBe('6.7k searched in 24h')

    const discZeroEffort = stage24hSummary({
      stage: 'discover',
      done: 24500,
      total: 91800,
      running: false,
      lastAtIso: '2026-12-25T04:59:00Z',
      nowMs: now,
      row: {
        scope: 'AL',
        stage: 'discover',
        done: 500,
        total: 1000,
        failed: 500,
        last_at: '2026-12-25T04:59:00Z',
        searched_24h: 0,
      },
    })
    expect(discZeroEffort.deltaLabel).toBe('0 searched in 24h')

    // Proves row.done (10,225) is used as the baseline rather than caller's done (24,500):
    // 20 / 10,205 = 0.196% -> +0.2%, whereas 20 / 24,480 = 0.08% -> <0.1%.
    const discBaseline = stage24hSummary({
      stage: 'discover',
      done: 24500,
      total: 91800,
      running: true,
      lastAtIso: '2026-12-25T04:59:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'discover',
        done: 10225,
        total: 91800,
        failed: 81575,
        last_at: '2026-12-25T04:59:00Z',
        discover_found_24h: 20,
      },
    })
    expect(discBaseline.deltaLabel).toBe('+20 found w/ YouTube (+0.2%) in 24h')

    const vids = stage24hSummary({
      stage: 'videos',
      done: 589151,
      total: 589151,
      running: false,
      lastAtIso: '2026-12-25T04:00:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'videos',
        done: 589151,
        total: 589151,
        failed: 0,
        last_at: '2026-12-25T04:00:00Z',
        added_24h: 18122,
      },
    })
    expect(vids.deltaLabel).toContain('+18.1k videos')

    const tx = stage24hSummary({
      stage: 'transcripts',
      done: 376000,
      total: 381000,
      running: false,
      lastAtIso: '2026-12-24T09:00:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'transcripts',
        done: 376000,
        total: 381000,
        failed: 2100,
        last_at: '2026-12-24T09:00:00Z',
        added_24h: 236,
      },
    })
    expect(tx.deltaLabel).toContain('+236 transcripts')
  })

  it('formats 24h speaker-labelled counts and marks running live (#5392)', () => {
    const now = Date.parse('2026-12-26T04:00:00Z')
    const runningDiarized = stage24hSummary({
      stage: 'transcripts_diarized',
      done: 1974,
      total: 375981,
      running: true,
      lastAtIso: '2026-12-26T03:59:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'transcripts_diarized',
        done: 1974,
        total: 375981,
        failed: 0,
        last_at: '2026-12-25T14:54:00Z',
        added_24h: 114,
      },
    })
    expect(runningDiarized.deltaLabel).toBe('+114 meetings (+6.1%) in 24h')
    expect(runningDiarized.statusLabel).toBe('Running now')
  })

  it('says when each speaker source ran, and never calls a finished run late (#5706)', () => {
    const now = Date.parse('2026-12-30T19:00:00Z')
    const one = { label: 'x', done: 1, total: 2 }
    const vidnavigator = speakerSourceNote(
      { ...one, key: 'vidnavigator', schedule: 'one_run', last_at: '2026-12-17T18:00:00Z' },
      now,
    )
    expect(vidnavigator).toEqual({ text: 'One run, December 17, 2026. Not scheduled', late: false })
    // Open Publica adds nothing on a night with no new meetings: not late.
    expect(
      speakerSourceNote({ ...one, key: 'openpublica_labels', schedule: 'nightly', last_at: '2026-12-26T19:00:00Z' }, now),
    ).toEqual({ text: 'Every night, last added 4d ago', late: false })
    expect(
      speakerSourceNote({ ...one, key: 'gemini', schedule: 'nightly', last_at: '2026-12-29T09:00:00Z' }, now),
    ).toEqual({ text: 'Every night, last added 34h ago', late: true })
    expect(
      speakerSourceNote({ ...one, key: 'gemini', schedule: 'nightly', last_at: '2026-12-30T18:40:00Z' }, now).text,
    ).toBe('Every night, last added in the last hour')
  })

  it('calls the speaker step overdue when Gemini stops, whatever Open Publica added (#5706)', () => {
    const now = Date.parse('2026-12-30T19:00:00Z')
    const summary = stage24hSummary({
      stage: 'transcripts_diarized',
      done: 67000,
      total: 376000,
      running: false,
      lastAtIso: '2026-12-30T09:00:00Z',
      nowMs: now,
      row: {
        scope: 'ALL',
        stage: 'transcripts_diarized',
        done: 67000,
        total: 376000,
        failed: 0,
        last_at: '2026-12-30T09:00:00Z',
        sources: [{ key: 'gemini', label: 'Gemini audio pass', done: 2892, total: 300000, last_at: '2026-12-28T09:00:00Z' }],
      },
    })
    expect(summary.statusKind).toBe('blocked')
    expect(summary.statusLabel).toBe('Overdue · 58h since last output')
  })

  it('marks analysis light as manual LLM readings instead of topic-nightly (#5392)', () => {
    expect(STAGE_REPORTING.analyses_light.triggerKind).toBe('manual')
    expect(STAGE_REPORTING.analyses_light.triggerLabel).toContain('Manual Run')
    const idle = stage24hSummary({
      stage: 'analyses_light',
      done: 54001,
      total: 375981,
      running: false,
      lastAtIso: '2026-12-21T04:28:00Z',
      nowMs: Date.parse('2026-12-26T04:00:00Z'),
    })
    expect(idle.statusLabel).toBe('Manual · no daily timer')
  })

  it('lists the archive.org job among the daily triggers (#5699)', () => {
    const job = DAILY_TRIGGER_SUMMARY.find((t) => t.name === 'archive-meetings-nightly')
    expect(job).toEqual({
      name: 'archive-meetings-nightly',
      cadence: '2:00 AM CT',
      feeds: 'archive.org meetings & transcripts',
    })
  })

  it('lists the local news job among the daily triggers, before the brief (#5673)', () => {
    const news = DAILY_TRIGGER_SUMMARY.find((t) => t.name === 'news-nightly')
    expect(news).toEqual({ name: 'news-nightly', cadence: '4:00 AM CT', feeds: 'Local news on town pages' })
  })
})
