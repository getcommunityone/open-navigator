import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import type { SpeakerTurn } from '../components/SpeakerTurnTranscript'

export interface TranscriptCue {
  start: number
  text: string
}

interface MeetingTranscript {
  video_id: string
  has_transcript: boolean
  language?: string | null
  segment_count: number
  segments: TranscriptCue[]
}

export interface MeetingWords {
  /** The speaker turns, when the meeting has them (`showTurns`). */
  turns: SpeakerTurn[]
  showTurns: boolean
  /** The words with their times: the turns' own, else the captions. */
  cues: TranscriptCue[]
  isLoading: boolean
  /** The speaker turns are on their way. */
  turnsLoading: boolean
  /** A request failed and there are no words to show: we can't say the meeting has none. */
  failed: boolean
}

const NO_TURNS: SpeakerTurn[] = []
const NO_CUES: TranscriptCue[] = []

/**
 * A recording's transcript: the speaker turns where the meeting was read (#3090 part 2), else the caption cues. The player
 * and the share of the meeting at the top of the page (#5835) read the same copy.
 */
export function useMeetingWords(
  meeting: { video_id?: string | null; event_meeting_id?: number | string; transcript_kind?: 'speaker_turns' | 'captions' } | null | undefined,
): MeetingWords {
  const videoId = meeting?.video_id
  const meetingId = meeting?.event_meeting_id
  const wantTurns = !!videoId && meeting?.transcript_kind === 'speaker_turns' && meetingId != null && meetingId !== ''
  const { data: turnsData, isLoading: turnsLoading, isError: turnsFailed } = useQuery<SpeakerTurn[]>({
    queryKey: ['meeting-turns', meetingId],
    queryFn: async () => {
      const response = await api.get(`/meeting/${meetingId}/turns`)
      return Array.isArray(response.data) ? response.data : []
    },
    enabled: wantTurns,
    staleTime: 5 * 60 * 1000,
  })
  const turns = wantTurns ? (turnsData ?? NO_TURNS) : NO_TURNS
  const showTurns = turns.length > 0

  const { data, isLoading: captionsLoading, isError: captionsFailed } = useQuery<MeetingTranscript>({
    queryKey: ['meeting-transcript', videoId],
    queryFn: async () => {
      const response = await api.get(`/meeting/${videoId}/transcript`)
      return response.data
    },
    // Captions only when there is no speaker-turn transcript to show.
    enabled: !!videoId && (!wantTurns || (!turnsLoading && turns.length === 0)),
    staleTime: 5 * 60 * 1000,
  })
  const isLoading = wantTurns ? turnsLoading || (!showTurns && captionsLoading) : captionsLoading

  // With speaker turns, their served text stands in for the cues, so "jump to where this was discussed" still works.
  const cues = useMemo<TranscriptCue[]>(
    () =>
      showTurns
        ? turns.filter((t) => !!t.text).map((t) => ({ start: t.start_seconds, text: t.text as string }))
        : (data?.segments ?? NO_CUES),
    [showTurns, turns, data],
  )
  const failed = !isLoading && cues.length === 0 && (turnsFailed || captionsFailed)
  return { turns, showTurns, cues, isLoading, turnsLoading, failed }
}
