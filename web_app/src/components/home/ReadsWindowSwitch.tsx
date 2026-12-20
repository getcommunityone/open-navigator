// #3036: plain-words period switch for the home topic maps (Past 3 months | Past year | All time).
// Stores the choice in ?window= (omitting the default 'quarter' so existing URLs stay clean).

export type ReadWindow = 'quarter' | 'year' | 'all'

export const WINDOW_PARAM = 'window'

export const WINDOW_OPTIONS: readonly { value: ReadWindow; label: string }[] = [
  { value: 'quarter', label: 'Past 3 months' },
  { value: 'year', label: 'Past year' },
  { value: 'all', label: 'All time' },
]

export function parseReadWindow(sp: URLSearchParams): ReadWindow {
  const raw = sp.get(WINDOW_PARAM)
  if (raw === 'year' || raw === 'all' || raw === 'quarter') return raw
  return 'quarter'
}

export function writeReadWindow(sp: URLSearchParams, next: ReadWindow): URLSearchParams {
  if (next === 'quarter') sp.delete(WINDOW_PARAM)
  else sp.set(WINDOW_PARAM, next)
  return sp
}

export default function ReadsWindowSwitch({
  value,
  onChange,
}: {
  value: ReadWindow
  onChange: (next: ReadWindow) => void
}) {
  return (
    <div
      role="group"
      aria-label="When"
      data-reads-window-switch=""
      className="inline-flex shrink-0 items-center rounded-md border border-stone-300 bg-white p-0.5 text-xs"
    >
      {WINDOW_OPTIONS.map((opt) => {
        const active = opt.value === value
        return (
          <button
            key={opt.value}
            type="button"
            aria-pressed={active}
            data-window-option={opt.value}
            onClick={() => {
              if (!active) onChange(opt.value)
            }}
            className={`rounded px-2 py-1 font-medium transition-colors ${
              active
                ? 'bg-teal-700 text-white'
                : 'text-stone-700 hover:bg-stone-100'
            }`}
          >
            {opt.label}
          </button>
        )
      })}
    </div>
  )
}
