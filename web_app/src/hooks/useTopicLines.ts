import { useMemo } from 'react'
import { blockLines, groupTurns } from '../components/SpeakerTurnTranscript'
import type { TopicLines } from '../components/meeting/TopicFilter'
import type { MeetingWords } from './useMeetingWords'

/** The lines the player's transcript lists, so the count at the top of the page is the count in the list (#5835). */
export function useTopicLines({ showTurns, turns, cues, isLoading, failed }: MeetingWords): TopicLines {
  return useMemo(
    () => ({
      lines: showTurns ? blockLines(groupTurns(turns)) : cues.map((c) => c.text),
      noun: showTurns ? 'turn' : 'line',
      across: !showTurns,
      loading: isLoading,
      failed,
    }),
    [showTurns, turns, cues, isLoading, failed],
  )
}
