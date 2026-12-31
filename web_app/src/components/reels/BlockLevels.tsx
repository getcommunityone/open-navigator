// Zoom out from the reader's block (#5624): Block, Neighborhood, ZIP code, town. An area with no clip can be seen but not pressed.
import type { LevelButton } from '../../utils/reels'

export default function BlockLevels({ levels, onPick }: { levels: readonly LevelButton[]; onPick: (level: LevelButton['level']) => void }) {
  if (levels.length < 2) return null
  return (
    <div role="group" aria-label="How close to home" data-testid="block-levels" className="mx-3 mb-1 flex shrink-0 gap-1 rounded-full bg-[#292524] p-1">
      {levels.map((l) => (
        <button
          key={l.level}
          type="button"
          aria-pressed={l.on}
          disabled={l.total === 0}
          onClick={() => onPick(l.level)}
          className={`min-h-[44px] min-w-0 flex-1 rounded-full px-1.5 text-[13px] font-bold leading-tight ${l.on ? 'bg-[#0f766e] text-white' : l.total === 0 ? 'text-stone-400' : 'text-stone-100 hover:bg-white/10'}`}
        >
          <span className="line-clamp-1">{l.label}</span>
          <span className="block text-xs font-semibold">{l.total.toLocaleString('en-US')}</span>
        </button>
      ))}
    </div>
  )
}
