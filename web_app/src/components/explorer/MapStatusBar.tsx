import type { ReactNode } from 'react'

/** The dark bar under a map (#5538): where the reader is, and what to do next. Both kinds of map use it. */
export default function MapStatusBar({ level, status, onReset, resetLabel = 'Back to the United States' }: { level: string; status: ReactNode; onReset?: () => void; resetLabel?: string }) {
  return (
    <div className="flex min-h-11 flex-wrap items-center gap-x-3 gap-y-0.5 rounded-lg bg-[#1c1917] px-3 py-1.5 text-[15px] text-white" data-testid="map-status-bar">
      <span className="font-semibold text-amber-200 max-sm:sr-only">{level}</span>
      <span className="min-w-0 flex-[1_1_12rem] leading-snug">{status}</span>
      {onReset ? (
        <button type="button" onClick={onReset} className="min-h-11 font-semibold text-teal-200 underline underline-offset-2 hover:text-white">
          {resetLabel}
        </button>
      ) : null}
    </div>
  )
}
