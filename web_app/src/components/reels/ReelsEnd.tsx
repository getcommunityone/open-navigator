// After the last clip of a chosen list (#5589): it says the list is over, and Clear goes back to the clips the reader left.
import { ArrowLeft } from 'lucide-react'
import { clipCount } from '../../utils/reelChoice'

export default function ReelsEnd({ total, name, onPrevious, onClear }: { total: number; name: string | null; onPrevious: () => void; onClear: () => void }) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 text-center text-white" data-testid="reels-end">
      <h2 className="font-display text-[28px] font-bold leading-tight">That’s all {clipCount(total)}</h2>
      {name && <p className="mt-2 text-[15px] text-stone-200">{name}</p>}
      <div className="mt-6 flex flex-wrap justify-center gap-2">
        <button type="button" onClick={onPrevious} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-[#292524] px-5 text-[15px] font-bold hover:bg-[#44403c]">
          <ArrowLeft size={18} aria-hidden="true" />Prev
        </button>
        <button type="button" onClick={onClear} className="min-h-[44px] rounded-full bg-[#0f766e] px-5 text-[15px] font-bold hover:bg-[#115e59]">Clear</button>
      </div>
    </div>
  )
}
