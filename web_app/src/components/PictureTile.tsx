import type { StoryPictureName } from '../utils/storyPictures'
import StoryPicture from './StoryPicture'

/** A topic or question to pick, with its drawing (#4359). Small on purpose: the list it filters stays near the top. */
export default function PictureTile({ picture, name, detail, detailTitle, on, onClick }: {
  picture: StoryPictureName
  name: string
  /** A real count in words, e.g. "8,983 meetings". */
  detail?: string
  detailTitle?: string
  on: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={on}
      className={`flex w-full items-center gap-3 overflow-hidden rounded-lg border text-left text-sm transition-colors ${
        on ? 'border-primary-600 bg-primary-50 ring-1 ring-primary-600' : 'border-gray-200 bg-white hover:border-primary-500'
      }`}
    >
      <StoryPicture name={picture} className="w-24 shrink-0 self-center" />
      <span className="min-w-0 py-1.5 pr-3">
        <span className={`block font-semibold leading-snug ${on ? 'text-primary-800' : 'text-gray-900'}`}>{name}</span>
        {detail && <span className="block text-xs text-gray-600" title={detailTitle}>{detail}</span>}
      </span>
    </button>
  )
}

/** The grid the tiles sit in: one column on a phone, up to four on a wide screen. */
export const TILE_GRID = 'grid gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'
