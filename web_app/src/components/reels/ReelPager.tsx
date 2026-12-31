// The round up and down buttons beside the card on a computer (owner, 2026-12-29): one meeting at a time, as the up and down
// arrow keys do (owner, 2026-12-31). Prev and Next on the card go through the meeting's clips.
import type { MouseEvent } from 'react'
import { ChevronDown, ChevronUp } from 'lucide-react'

/** From this width there is room beside the card for the two buttons. */
export const REELS_ARROWS = '(min-width: 768px)'

const round = 'grid h-12 w-12 place-items-center rounded-full bg-[#44403c] text-white shadow-md hover:bg-[#57534e] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-400 aria-disabled:cursor-default aria-disabled:opacity-40 aria-disabled:hover:bg-[#44403c]'

export default function ReelPager({ canPrevious, canNext, onPrevious, onNext }: {
  canPrevious: boolean
  canNext: boolean
  onPrevious: () => void
  onNext: () => void
}) {
  // After a click the keys go back to the page, so Space plays the new clip. A press from the keyboard keeps its place.
  // At an end of the list a button is only marked off, so the keyboard doesn't lose its place when it gets there.
  const press = (can: boolean, run: () => void) => (e: MouseEvent<HTMLButtonElement>) => {
    if (e.detail > 0) e.currentTarget.blur()
    if (can) run()
  }
  return (
    // No width of its own: the card stays where it was, and the buttons stand in the space beside it.
    <div className="relative w-0 shrink-0 lg:-mx-2" data-testid="reel-pager">
      <div className="absolute left-3 top-1/2 flex -translate-y-1/2 flex-col gap-4 lg:left-0 lg:-translate-x-1/2">
        <button type="button" onClick={press(canPrevious, onPrevious)} aria-disabled={!canPrevious} aria-label="Meeting before" title="Meeting before" className={round}>
          <ChevronUp size={24} strokeWidth={2.5} aria-hidden="true" />
        </button>
        <button type="button" onClick={press(canNext, onNext)} aria-disabled={!canNext} aria-label="Next meeting" title="Next meeting" className={round}>
          <ChevronDown size={24} strokeWidth={2.5} aria-hidden="true" />
        </button>
      </div>
    </div>
  )
}
