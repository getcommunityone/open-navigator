// "Save" on a decision (#5475): keeps it on this device, with no account. Pressing it again takes it off the list. Either
// press shows a message with Undo (#5593).
import { Bookmark } from 'lucide-react'
import { showNotice } from '../lib/notice'
import { isSaved, listSaved, MAX_SAVED, restoreSaved, SAVED_PATH, savedOnDevice, toggleSaved, useSavedDecisions, type SavedEntry } from '../lib/savedDecisions'

const BASE = 'inline-flex min-h-[44px] shrink-0 items-center gap-1.5 border text-sm font-semibold'
const LIGHT = { off: 'border-stone-400 bg-white text-stone-900 hover:bg-stone-50', on: 'border-[#0f766e] bg-teal-50 text-teal-900' }
/** No outline until it is saved: one of a row of plain buttons under a feed card (#5532). */
const PLAIN = { off: 'border-transparent bg-transparent text-stone-900 hover:bg-stone-100', on: LIGHT.on }
const DARK = { off: 'border-white/70 text-white', on: 'border-white bg-white text-stone-950' }

/** What the button is called: the visible word, then which decision. */
// eslint-disable-next-line react-refresh/only-export-components
export function saveLabel(saved: boolean, headline: string): string {
  return saved ? `Saved: ${headline}. Press to take it off your list.` : `Save: ${headline}`
}

/**
 * One press of Save, or of Remove in the saved list: the decision goes on the list (or comes off it) first, then the
 * reader is told, with Undo, and the caller hears which.
 * The save never depends on a caller listening: a Home card passes no `onChange` (#5502).
 */
// eslint-disable-next-line react-refresh/only-export-components
export function pressSave(entry: SavedEntry, onChange?: (saved: boolean) => void): boolean {
  const before = listSaved()
  const at = before.findIndex((d) => d.id === entry.id)
  const saved = toggleSaved(entry)
  if (saved) {
    showNotice({
      text: savedOnDevice() ? 'Saved on this device' : 'Saved until you close this page',
      link: { to: SAVED_PATH, label: 'View' },
      undo: () => {
        if (isSaved(entry.id)) toggleSaved(entry)
        // A full list drops its oldest for a new one: that comes back too.
        if (before.length === MAX_SAVED) restoreSaved(before[MAX_SAVED - 1], MAX_SAVED - 1)
      },
    })
  } else {
    showNotice({ text: 'Removed from your saved list', undo: () => restoreSaved(before[at], at) })
  }
  onChange?.(saved)
  return saved
}

export default function SaveDecisionButton({ entry, dark = false, plain = false, onChange }: {
  entry: SavedEntry
  /** On the Reels page's dark stage. */
  dark?: boolean
  plain?: boolean
  onChange?: (saved: boolean) => void
}) {
  const saved = useSavedDecisions().some((d) => d.id === entry.id)
  const tone = dark ? DARK : plain ? PLAIN : LIGHT
  return (
    <button
      type="button"
      className={`${BASE} ${plain ? 'rounded-lg px-2 min-[420px]:px-3' : 'rounded-full px-3'} ${saved ? tone.on : tone.off}`}
      aria-label={saveLabel(saved, entry.headline)}
      data-testid="save-decision"
      onClick={(e) => {
        // A card that is itself a link doesn't open on Save.
        e.stopPropagation()
        pressSave(entry, onChange)
      }}
    >
      <Bookmark size={16} aria-hidden="true" fill={saved ? 'currentColor' : 'none'} />
      {saved ? 'Saved' : 'Save'}
    </button>
  )
}
