// "Play all 411" (#5589): the clips of a topic, a place, a state, a meeting or a search become the list Reels plays. One clip
// needs no list, so it has no button.
import { Play } from 'lucide-react'
import { playAllLabel } from '../../utils/reelChoice'

export default function PlayAll({ count, of, onPress, className = '' }: {
  count: number
  /** What the clips are of, for a screen reader: "Play all 399: Mobile, AL". */
  of: string
  onPress: () => void
  className?: string
}) {
  if (count < 2) return null
  return (
    <button type="button" onClick={onPress} aria-label={`${playAllLabel(count)}: ${of}`} data-testid="play-all" className={`inline-flex min-h-[44px] shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-full bg-[#0f766e] px-4 text-[15px] font-bold text-white hover:bg-[#115e59] ${className}`}>
      <Play size={16} fill="currentColor" aria-hidden="true" />{playAllLabel(count)}
    </button>
  )
}
