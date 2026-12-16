import type { PipelineStage } from '../../api/batchJobs'

// The Batch jobs stage table's shape: one definition for the real table and for its loading skeleton (#3687).

/** Fixed-width Failed and Run columns, so the progress column lines up across rows. */
export const STAGE_COLS = 'grid grid-cols-[1.4fr_0.8fr_minmax(0,1.7fr)_4.5rem_6.5rem] items-center gap-3'

export const STAGE_LIST: PipelineStage[] = [
  'discover',
  'videos',
  'transcripts',
  'transcripts_diarized',
  'analyses_light',
  'reports_light',
  'analyses_full',
  'reports_full',
]

export const STAGE_LABEL: Record<string, string> = {
  discover: 'Discover',
  videos: 'Videos',
  transcripts: 'Transcripts',
  transcripts_diarized: 'Speaker-labelled transcripts (Gemini)',
  analyses_light: 'Analysis light',
  reports_light: 'Reports light',
  analyses_full: 'Analysis full',
  reports_full: 'Reports full',
}

export const STAGE_HEADS: { head: string; align?: 'right' }[] = [
  { head: 'Stage' },
  { head: 'Last activity' },
  { head: 'Progress' },
  { head: 'Failed', align: 'right' },
  { head: 'Run', align: 'right' },
]
