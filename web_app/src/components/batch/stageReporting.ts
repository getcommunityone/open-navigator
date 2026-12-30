import type { BatchJobsTotals, PipelineStage, SpeakerSource, StageReportRow } from '../../api/batchJobs'
import { formatCompactNumber } from '../../utils/formatCompact'

export type TriggerKind = 'continuous' | 'scheduled' | 'manual' | 'opt-in'

export type StageReportingMeta = {
  /** Short plain-English trigger source shown on the stage row. */
  triggerLabel: string
  /** Longer tooltip explaining what starts this stage. */
  triggerDetail: string
  /** Drives the badge colour on the stage row. */
  triggerKind: TriggerKind
  /** Explains what the stage's denominator / expected count means. */
  expectedNote: string
  /** Expected cadence window in hours for a scheduled/continuous job (used for overdue detection). */
  expectedEveryHours?: number
  /** True when `total` is only what we already hold, not a fixed target (avoid misleading 100%). */
  openEndedTotal?: boolean
  /** Plain label for the stage immediately before this one, if any. */
  priorStageLabel?: string
}

export const STAGE_REPORTING: Record<string, StageReportingMeta> = {
  discover: {
    triggerLabel: 'discover-watch · continuous',
    triggerDetail:
      'Started continuously by the discover-watch systemd service (or manually via Run). YouTube search pauses when daily quota runs out and resumes after midnight Pacific.',
    triggerKind: 'continuous',
    expectedEveryHours: 24,
    expectedNote: 'All known US jurisdictions in this filter (counties, cities, towns, school & special districts).',
  },
  videos: {
    triggerLabel: 'youtube-new-videos (2:15 AM) · openpublica (3:00 AM)',
    triggerDetail:
      'New videos are pulled nightly by youtube-new-videos.timer (2:15 AM CT) and openpublica-nightly.timer (3:00 AM CT), or manually via Run.',
    triggerKind: 'scheduled',
    expectedEveryHours: 26,
    expectedNote: 'No fixed cap yet — grows as Discover finds more channels. Count is meeting videos loaded so far.',
    openEndedTotal: true,
    priorStageLabel: 'Discover',
  },
  transcripts: {
    triggerLabel: 'youtube-new-videos (2:15 AM · 22h captions) · openpublica (3:00 AM)',
    triggerDetail:
      'youtube-new-videos.timer (2:15 AM CT) fetches today’s YouTube captions first and then spends the rest of its 22-hour window working through the uncaptioned YouTube backlog (0 extra API quota). Open Publica transcripts pull nightly at 3:00 AM CT.',
    triggerKind: 'scheduled',
    expectedEveryHours: 26,
    expectedNote: '1 transcript per attempted/held video; daily 22h YouTube caption pass works through uncaptioned meetings best-first.',
    priorStageLabel: 'Videos',
  },
  transcripts_diarized: {
    triggerLabel: 'gemini-free-daily (2:30 AM) · openpublica (3:00 AM)',
    triggerDetail:
      'Gemini labels a small batch every night (gemini-free-daily.timer, 2:30 AM CT). Open Publica’s speaker labels come with its transcripts (openpublica-nightly.timer, 3:00 AM CT), and our rules then add names. Paid batches only run on explicit owner approval.',
    triggerKind: 'opt-in',
    expectedEveryHours: 26,
    expectedNote:
      'Meetings we know the speakers of, each counted once even when two sources labelled it. Not expected to reach every transcript.',
    priorStageLabel: 'Transcripts',
  },
  analyses_light: {
    triggerLabel: 'Manual Run · LLM readings',
    triggerDetail:
      'Runs when triggered manually via Run (Jev reading or Lite Part 1). Nightly topic-nightly only runs SQL/dbt keyword topics and weekly editions.',
    triggerKind: 'manual',
    expectedNote: 'Expected: 1 Jev reading or lite Part 1 stamp per transcript held.',
    priorStageLabel: 'Transcripts',
  },
  reports_light: {
    triggerLabel: 'Manual Run only',
    triggerDetail:
      'No nightly timer is attached. Click Run (or Run all) to generate Part 2 reports from Analysis light.',
    triggerKind: 'manual',
    expectedNote: 'Expected: 1 Part 2 report per lite Part 1 stamp (not every Jev reading).',
    priorStageLabel: 'Analysis light',
  },
  analyses_full: {
    triggerLabel: 'Manual Run only · opt-in',
    triggerDetail:
      'Opt-in deep analysis. Only runs when you check filters and click Run.',
    triggerKind: 'opt-in',
    expectedNote: 'Opt-in subset of transcripts — not expected to reach 100%.',
    priorStageLabel: 'Transcripts',
  },
  reports_full: {
    triggerLabel: 'Manual Run only · opt-in',
    triggerDetail:
      'No nightly timer is attached. Runs manually for videos that already have Analysis full.',
    triggerKind: 'opt-in',
    expectedNote: 'Expected: 1 deep Part 2 report per Analysis full stamp.',
    priorStageLabel: 'Analysis full',
  },
}

export const TRIGGER_BADGE_CLASS: Record<TriggerKind, string> = {
  continuous: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  scheduled: 'border-sky-200 bg-sky-50 text-sky-800',
  manual: 'border-amber-200 bg-amber-50 text-amber-800',
  'opt-in': 'border-slate-200 bg-slate-100 text-slate-600',
}

/** Compact daily-schedule reference shown above the stage table. */
export const DAILY_TRIGGER_SUMMARY = [
  { name: 'discover-watch', cadence: 'Continuous daemon', feeds: '1 · Discover' },
  { name: 'archive-meetings-nightly', cadence: '2:00 AM CT', feeds: 'archive.org meetings & transcripts' },
  { name: 'youtube-new-videos', cadence: '2:15 AM CT (22h pass)', feeds: '2 · Videos & 3 · Transcripts' },
  { name: 'gemini-free-daily', cadence: '2:30 AM CT', feeds: '4 · Speaker-labelled' },
  { name: 'openpublica-nightly', cadence: '3:00 AM CT', feeds: '2 · Videos, 3 · Transcripts & 4 · Speaker-labelled' },
  { name: 'news-nightly', cadence: '4:00 AM CT', feeds: 'Local news on town pages' },
  { name: 'topic-nightly', cadence: '5:30 AM CT', feeds: 'Topics & weekly editions (dbt)' },
  { name: 'coverage-report', cadence: '7:30 AM CT', feeds: 'Daily email snapshot' },
] as const

export const DAGSTER_UI_URL = 'http://127.0.0.1:3100'

export type Stage24hStatusKind = 'active' | 'ok' | 'warn' | 'blocked' | 'manual' | 'unknown'

export type Stage24hSummary = {
  /** Compact `+N (+X.X%)` line when real 24h delta exists; null if API doesn't report it yet. */
  deltaLabel: string | null
  /** Short plain-English blockage / freshness status. */
  statusLabel: string
  statusKind: Stage24hStatusKind
  /** Optional tooltip explaining the 24h check. */
  detail: string
}

/**
 * When a speaker source last added a meeting and whether it runs by itself (#5706). A source that ran once says so and
 * is never late. A nightly source is late only when Gemini, which always has meetings waiting, adds none for a day:
 * Open Publica adds nothing on nights when it has no new meetings.
 */
export function speakerSourceNote(source: SpeakerSource, nowMs: number = Date.now()): { text: string; late: boolean } {
  const at = source.last_at ? Date.parse(source.last_at) : NaN
  if (source.schedule === 'one_run') {
    if (!Number.isFinite(at)) return { text: 'One run, not scheduled', late: false }
    const day = new Date(at).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })
    return { text: `One run, ${day}. Not scheduled`, late: false }
  }
  if (!Number.isFinite(at)) return { text: 'Every night', late: false }
  const hours = Math.max(0, (nowMs - at) / 3_600_000)
  const ago = hours < 1 ? 'in the last hour' : hours < 48 ? `${Math.round(hours)}h ago` : `${Math.round(hours / 24)}d ago`
  return { text: `Every night, last added ${ago}`, late: source.key === 'gemini' && hours > 26 }
}

/** Computes real % change relative to the prior 24h count (baseline = done - added). */
export function format24hDelta(added24h: number, done: number, unitLabel: string): string {
  const n = Math.max(0, Math.round(added24h))
  if (n === 0) return `0 ${unitLabel} (0%) in 24h`
  const prior = Math.max(0, done - n)
  if (prior <= 0) return `+${formatCompactNumber(n)} ${unitLabel} in 24h`
  const pct = (n / prior) * 100
  const pctText = pct < 0.1 ? '<0.1%' : `+${pct >= 10 ? Math.round(pct) : pct.toFixed(1)}%`
  return `+${formatCompactNumber(n)} ${unitLabel} (${pctText}) in 24h`
}

/**
 * Computes the real 24h delta, freshness, and blockage indicator for a stage
 * using only real fields present in `row` and `totals` (never fabricated data).
 */
export function stage24hSummary(params: {
  stage: PipelineStage | string
  row?: StageReportRow
  totals?: BatchJobsTotals
  done: number
  total: number
  running: boolean
  lastAtIso?: string
  nowMs?: number
}): Stage24hSummary {
  const { stage, row, totals, done, total, running, nowMs = Date.now() } = params
  const meta = STAGE_REPORTING[stage]
  // The speaker step runs late when Gemini does; another source's newer label mustn't hide that (#5706).
  const gemini = stage === 'transcripts_diarized' && !running ? row?.sources?.find((s) => s.key === 'gemini') : undefined
  const lastAtIso = gemini?.last_at || params.lastAtIso
  const lastMs = lastAtIso ? Date.parse(lastAtIso) : NaN
  const ageHours = Number.isFinite(lastMs) ? Math.max(0, (nowMs - lastMs) / 3_600_000) : null

  // Real 24h delta where the API already returns it.
  let deltaLabel: string | null = null
  let errors24h = 0
  if (stage === 'discover' && row) {
    const searched = Number(row.searched_24h ?? 0)
    const siteChecked = Number(row.site_checked_24h ?? 0)
    const effort: string[] = []
    if (row.searched_24h != null && searched > 0) {
      effort.push(`${formatCompactNumber(searched)} searched`)
    }
    if (row.site_checked_24h != null && siteChecked > 0) {
      effort.push(`${formatCompactNumber(siteChecked)} site checks`)
    }
    if (row.discover_found_24h != null) {
      const foundText = format24hDelta(row.discover_found_24h, row.done, 'found w/ YouTube')
      deltaLabel = effort.length ? `${foundText} (${effort.join(' · ')})` : foundText
    } else if (effort.length) {
      deltaLabel = `${effort.join(' · ')} in 24h`
    } else if (row.searched_24h != null) {
      deltaLabel = '0 searched in 24h'
    }
  } else if (stage === 'videos' && row?.added_24h != null) {
    deltaLabel = format24hDelta(row.added_24h, done, 'videos')
  } else if (stage === 'transcripts' && row?.added_24h != null) {
    deltaLabel = format24hDelta(row.added_24h, done, 'transcripts')
  } else if (stage === 'transcripts_diarized' && row?.added_24h != null) {
    deltaLabel = format24hDelta(row.added_24h, done, 'meetings')
  } else if (stage === 'analyses_light' && totals?.files_analysis_recent != null) {
    deltaLabel = format24hDelta(totals.files_analysis_recent, done, 'analyses')
    errors24h = Number(totals.files_analysis_errors_recent ?? 0)
  } else if (stage === 'reports_light' && totals?.files_reports_recent != null) {
    deltaLabel = format24hDelta(totals.files_reports_recent, done, 'reports')
    errors24h = Number(totals.files_reports_errors_recent ?? 0)
  }

  // Freshness / blockage verdict.
  if (running) {
    return {
      deltaLabel,
      statusLabel: 'Running now',
      statusKind: 'active',
      detail: 'Worker is actively processing this stage right now.',
    }
  }

  if (errors24h > 0) {
    return {
      deltaLabel,
      statusLabel: `Blocked · ${formatCompactNumber(errors24h)} errors (24h)`,
      statusKind: 'blocked',
      detail: `${errors24h} errors recorded in the last 24 hours.`,
    }
  }

  if (meta?.triggerKind === 'manual' || (meta?.triggerKind === 'opt-in' && !meta.expectedEveryHours)) {
    return {
      deltaLabel,
      statusLabel: 'Manual · no daily timer',
      statusKind: 'manual',
      detail: 'No nightly timer triggers this stage. Click Run to advance it.',
    }
  }

  if (ageHours == null) {
    return {
      deltaLabel,
      statusLabel: 'No recent timestamp',
      statusKind: 'unknown',
      detail: 'API did not return a last-activity timestamp for this stage.',
    }
  }

  const expectedH = meta?.expectedEveryHours ?? 26
  if (ageHours > expectedH) {
    return {
      deltaLabel,
      statusLabel: `Overdue · ${Math.round(ageHours)}h since last output`,
      statusKind: 'blocked',
      detail: `Expected output within ${expectedH}h; last recorded activity was ${Math.round(ageHours)}h ago. Check systemd journal for this service.`,
    }
  }

  if (stage === 'transcripts_diarized' && ageHours >= 23) {
    return {
      deltaLabel,
      statusLabel: `Due soon · last ${Math.round(ageHours)}h ago`,
      statusKind: 'warn',
      detail: 'Last output was ~24h ago. Check gemini-free-daily.service if no new batch lands.',
    }
  }

  if (done < total && ageHours <= expectedH) {
    return {
      deltaLabel,
      statusLabel: `Ran in last 24h (${Math.round(ageHours)}h ago)`,
      statusKind: 'ok',
      detail: `Latest output landed ${Math.round(ageHours)}h ago (within the ${expectedH}h daily window).`,
    }
  }

  return {
    deltaLabel,
    statusLabel: `Up to date (${Math.round(ageHours)}h ago)`,
    statusKind: 'ok',
    detail: `Latest output landed ${Math.round(ageHours)}h ago.`,
  }
}

export const STATUS_24H_CLASS: Record<Stage24hStatusKind, string> = {
  active: 'text-emerald-700 bg-emerald-50 border-emerald-200',
  ok: 'text-slate-700 bg-slate-50 border-slate-200',
  warn: 'text-amber-800 bg-amber-50 border-amber-200',
  blocked: 'text-rose-800 bg-rose-50 border-rose-200',
  manual: 'text-amber-800 bg-amber-50 border-amber-200',
  unknown: 'text-slate-500 bg-slate-50 border-slate-200',
}

/**
 * Plain-English note comparing this stage against its expected denominator and
 * prior stage count, using only real numbers from the stage report payload.
 */
export function stageBacklogNote(params: {
  stage: PipelineStage | string
  done: number
  total: number
  running: boolean
  videosDone?: number
  transcriptsDone?: number
}): string | null {
  const { stage, done, total, running, videosDone = 0 } = params
  const remaining = Math.max(0, total - done)

  if (stage === 'discover') {
    if (remaining <= 0) return null
    return running
      ? `${formatCompactNumber(remaining)} places still to search`
      : `${formatCompactNumber(remaining)} places not searched yet`
  }

  if (stage === 'videos') {
    return running
      ? 'Growing as new channels and nightly feeds arrive (no fixed total)'
      : 'No fixed total yet — grows as Discover finds more channels'
  }

  if (stage === 'transcripts') {
    const uncheckedVideos = Math.max(0, videosDone - total)
    const parts: string[] = []
    if (remaining > 0) {
      parts.push(`${formatCompactNumber(remaining)} attempted left`)
    }
    if (uncheckedVideos > 0) {
      parts.push(
        `${formatCompactNumber(uncheckedVideos)} loaded video${uncheckedVideos === 1 ? '' : 's'} not yet checked for captions`,
      )
    }
    if (!parts.length) return null
    return parts.join(' · ')
  }

  if (stage === 'transcripts_diarized') {
    return 'Each meeting counted once, from every source'
  }

  if (stage === 'analyses_light') {
    if (remaining <= 0) return null
    return `${formatCompactNumber(remaining)} transcripts waiting for a reading`
  }

  if (stage === 'reports_light') {
    if (remaining <= 0) return null
    return `${formatCompactNumber(remaining)} lite analyses waiting for a report`
  }

  if (stage === 'analyses_full') {
    return 'Opt-in subset only — pick filters before running'
  }

  if (stage === 'reports_full') {
    if (remaining <= 0) return null
    return `${formatCompactNumber(remaining)} full analyses waiting for a report`
  }

  return null
}

/**
 * Formats the primary count line cleanly. For open-ended stages like Videos
 * where `done === total`, avoid showing a misleading `584k / 584k · 100%`.
 */
export function isOpenEndedAtCap(stage: string, done: number, total: number): boolean {
  const meta = STAGE_REPORTING[stage]
  return Boolean(meta?.openEndedTotal && total > 0 && done === total)
}
