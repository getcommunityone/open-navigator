// "Save" on a decision (#5475): keeps it on this device, with no account. Pressing it again takes it off the list.
import { Bookmark } from 'lucide-react'
import { toggleSaved, useSavedDecisions, type SavedEntry } from '../lib/savedDecisions'

const BASE = 'inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-full border px-3 text-sm font-semibold'
const LIGHT = { off: 'border-stone-400 bg-white text-stone-900 hover:bg-stone-50', on: 'border-[#0f766e] bg-teal-50 text-teal-900' }
const DARK = { off: 'border-white/70 text-white', on: 'border-white bg-white text-stone-950' }

/** What the button is called: the visible word, then which decision. */
// eslint-disable-next-line react-refresh/only-export-components
export function saveLabel(saved: boolean, headline: string): string {
  return saved ? `Saved: ${headline}. Press to take it off your list.` : `Save: ${headline}`
}

export default function SaveDecisionButton({ entry, dark = false, onChange }: {
  entry: SavedEntry
  /** On the Reels page's dark stage. */
  dark?: boolean
  onChange?: (saved: boolean) => void
}) {
  const saved = useSavedDecisions().some((d) => d.id === entry.id)
  const tone = dark ? DARK : LIGHT
  return (
    <button
      type="button"
      className={`${BASE} ${saved ? tone.on : tone.off}`}
      aria-label={saveLabel(saved, entry.headline)}
      data-testid="save-decision"
      onClick={(e) => {
        // A card that is itself a link doesn't open on Save.
        e.stopPropagation()
        onChange?.(toggleSaved(entry))
      }}
    >
      <Bookmark size={16} aria-hidden="true" fill={saved ? 'currentColor' : 'none'} />
      {saved ? 'Saved' : 'Save'}
    </button>
  )
}
