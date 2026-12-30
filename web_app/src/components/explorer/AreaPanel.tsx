import type { ReactNode } from 'react'
import { XMarkIcon } from '@heroicons/react/24/outline'
import InlineSkeleton from '../loading/InlineSkeleton'
import { pct, type Share } from '../../utils/meetingMeasures'

export interface AreaReading {
  share: Share | null
  /** Its place in the order the map's colours run, among `among` areas that can be compared. */
  rank?: number | null
  among?: number
  /** "states", "counties". */
  noun?: string
  /** Meetings on record, for an area with too few to compare. */
  counted?: { n: number; of: number } | null
}

function Reading({ reading, label, of }: { reading: AreaReading; label: string; of: string }) {
  const { share, rank, among, noun, counted } = reading
  if (!share) {
    return (
      <div className="mt-1">
        <p className="m-0 text-[15px] font-semibold text-slate-800">Too little on record to compare</p>
        {counted ? (
          <p className="m-0 text-[13px] text-slate-600">{counted.of ? `Came up in ${counted.n.toLocaleString('en-US')} of ${counted.of.toLocaleString('en-US')} recorded ${counted.of === 1 ? 'meeting' : 'meetings'}` : 'We hold no recorded meetings here.'}</p>
        ) : null}
      </div>
    )
  }
  return (
    <>
      <div className="mt-1 flex items-start justify-between gap-2">
        <span className="text-3xl font-bold tabular-nums text-slate-900">{pct(share.value)}</span>
        {rank && among ? (
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[13px] font-semibold text-slate-700">
            #{rank} of {among} {noun}
          </span>
        ) : null}
      </div>
      <p className="m-0 text-sm font-semibold text-slate-700">{label}</p>
      <p className="m-0 text-[13px] text-slate-600">
        {share.n.toLocaleString('en-US')} of {share.of.toLocaleString('en-US')} {of}
      </p>
    </>
  )
}

interface Props {
  /** The area the map, the pickers and the lists are on. */
  place: string
  /** Its own figure; none for the whole country, or when it could not be loaded. */
  reading: AreaReading | 'loading' | null
  label: string
  of: string
  help: ReactNode
  /** What pointing at the map does here, for a reader with a pointer. */
  hint: string
  /** The open area's own quote. */
  children?: ReactNode
  /** The area the pointer is on or was last on. It never replaces the open one. */
  pointed?: { name: string; reading: AreaReading; onClose: () => void; details?: ReactNode } | null
}

/** The first card beside the map (#5597): the open area and its figure, then the area pointed at, named apart from it. */
export default function AreaPanel({ place, reading, label, of, help, hint, children, pointed }: Props) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4" data-testid="area-panel">
      <div className="flex items-start justify-between gap-2">
        <h2 className="m-0 !font-sans text-[17px] font-semibold leading-snug text-slate-900">{place}</h2>
        {help}
      </div>
      {reading === 'loading' ? (
        <p className="m-0 mt-2 text-sm">
          <InlineSkeleton width="18ch" />
        </p>
      ) : reading ? (
        <Reading reading={reading} label={label} of={of} />
      ) : null}
      {children}
      {pointed ? (
        <section className="mt-3 border-t border-slate-200 pt-2" aria-label={`Pointed at: ${pointed.name}`} aria-live="polite" data-testid="pointed-at">
          <div className="flex items-center justify-between gap-2">
            <h3 className="m-0 !font-sans text-[15px] font-semibold leading-snug text-slate-900">
              <span className="font-normal text-slate-600">Pointed at:</span> {pointed.name}
            </h3>
            <button type="button" onClick={pointed.onClose} aria-label={`Close ${pointed.name}`} className="-mr-2 inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-slate-700 hover:bg-slate-100">
              <XMarkIcon className="h-5 w-5" aria-hidden />
            </button>
          </div>
          <Reading reading={pointed.reading} label={label} of={of} />
          {pointed.details}
        </section>
      ) : (
        <p className="m-0 mt-2 text-[13px] leading-snug text-slate-600 [@media(hover:none)]:hidden">{hint}</p>
      )}
      <p className="m-0 mt-2 text-[13px] leading-snug text-slate-600">
        Showing <span className="font-medium text-slate-800">{`${label.toLowerCase()}, as a share of ${of}`}</span>.
      </p>
    </div>
  )
}
