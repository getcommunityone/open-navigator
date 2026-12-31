import { useId, useState, type ReactNode } from 'react'
import { PauseIcon, PlayIcon } from '@heroicons/react/24/outline'
import { InfoHelpTrigger } from '../InfoHelpTrigger'
import { CENSUS_SCALES, type CensusScaleId } from '../../utils/censusMapTransforms'
import type { CensusValueMode } from '../../utils/censusMapValueMode'
import { CENSUS_MAP_UI_HELP } from '../../utils/censusDataDictionary'

export interface PickerOption {
  value: string
  label: string
}

/** A labelled picker, as tall as a thumb. */
export function MapPicker({ label, quiet = false, help, value, options, onPick }: { label: string; /** The label is only heard on a phone, where the value says it (#5863). */ quiet?: boolean; help?: string; value: string; options: readonly PickerOption[]; onPick: (value: string) => void }) {
  const id = useId()
  return (
    <div className="min-w-0 flex-1">
      <div className={`flex min-h-6 items-center gap-1 ${quiet ? 'max-sm:sr-only' : ''}`}>
        <label htmlFor={id} className="text-[13px] font-semibold text-slate-700">
          {label}
        </label>
        {help ? <InfoHelpTrigger help={help} topic={label} align="left" /> : null}
      </div>
      <select
        id={id}
        value={value}
        onChange={(e) => onPick(e.target.value)}
        className="h-11 w-full min-w-0 rounded-lg border border-slate-500 bg-white px-3 text-[15px] text-slate-900"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

function Choices<T extends string>({ label, help, value, choices, onPick, off }: { label: string; help: string; value: T; choices: readonly { id: T; label: string }[]; onPick: (id: T) => void; off?: readonly { id: T; why: string }[] }) {
  const whyId = useId()
  const whyOff = (id: T) => off?.find((o) => o.id === id)?.why
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
      <span className="inline-flex w-24 shrink-0 items-center gap-1 text-[13px] font-semibold text-slate-700">
        {label}
        <InfoHelpTrigger help={help} topic={label} align="left" />
      </span>
      <span className="flex flex-wrap gap-1.5">
        {choices.map((c) => (
          <button
            key={c.id}
            type="button"
            aria-pressed={c.id === value}
            disabled={Boolean(whyOff(c.id))}
            aria-describedby={whyOff(c.id) ? `${whyId}-${c.id}` : undefined}
            onClick={() => onPick(c.id)}
            className={`min-h-11 rounded-lg border px-3 text-[14px] font-semibold ${
              whyOff(c.id) ? 'cursor-not-allowed border-dashed border-slate-400 bg-slate-50 text-slate-600' : c.id === value ? 'border-teal-700 bg-teal-700 text-white' : 'border-slate-400 bg-white text-slate-800 hover:bg-slate-50'
            }`}
          >
            {c.label}
          </button>
        ))}
        {off?.map((o) => <span key={o.id} id={`${whyId}-${o.id}`} className="w-full text-[13px] text-slate-700">{`${choices.find((c) => c.id === o.id)?.label}: ${o.why}`}</span>)}
      </span>
    </div>
  )
}

const NUMBERS: { id: CensusValueMode; label: string }[] = [
  { id: 'raw', label: 'The figure' },
  { id: 'yoy', label: 'Change from last year' },
  { id: 'vs_natl', label: 'Compared with the average of the states' },
]
const VIEWS: { id: 'filled' | 'bubble'; label: string }[] = [
  { id: 'filled', label: 'Filled map' },
  { id: 'bubble', label: 'Bubbles' },
]

interface Props {
  states: readonly PickerOption[]
  /** '' is the whole country. */
  state: string
  onState: (id: string) => void
  /** The open state's counties; empty when no state is open. */
  counties: readonly PickerOption[]
  county: string
  onCounty: (id: string) => void
  years: readonly string[]
  year: string
  onYear: (year: string) => void
  yearHelp: string
  playing: boolean
  onPlay: () => void
  numbers: CensusValueMode
  onNumbers: (m: CensusValueMode) => void
  /** Why "Change from last year" can't be picked here, or null when it can. */
  noChange?: string | null
  /** Why "Compared with the average of the states" can't be picked here, or null when it can. */
  noCompare?: string | null
  view: 'filled' | 'bubble'
  onView: (v: 'filled' | 'bubble') => void
  scale: CensusScaleId
  onScale: (s: CensusScaleId) => void
  /** Shown beside "More map options": the place search, and the button that brings the measures back. */
  children?: ReactNode
}

/** What "More map options" opens. */
export function MapOptions(p: Pick<Props, 'numbers' | 'onNumbers' | 'noChange' | 'noCompare' | 'view' | 'onView' | 'scale' | 'onScale'>) {
  const off: { id: CensusValueMode; why: string }[] = []
  if (p.noChange) off.push({ id: 'yoy', why: p.noChange })
  if (p.noCompare) off.push({ id: 'vs_natl', why: p.noCompare })
  return (
    <>
      <Choices label="Numbers" help={CENSUS_MAP_UI_HELP.mapValue} value={p.numbers} choices={NUMBERS} onPick={p.onNumbers} off={off} />
      <Choices label="View" help={`${CENSUS_MAP_UI_HELP.vizFilled}\n\n${CENSUS_MAP_UI_HELP.vizBubble}`} value={p.view} choices={VIEWS} onPick={p.onView} />
      <Choices label="Color" help={CENSUS_MAP_UI_HELP.scale} value={p.scale} choices={CENSUS_SCALES} onPick={p.onScale} />
    </>
  )
}

/** State, County and Year in plain sight, and the rest behind "More map options" (#5538). The icon buttons these replace
 *  showed only on a wide computer screen, so a phone could not change the year. */
export default function MapPickers(p: Props) {
  const [open, setOpen] = useState(false)
  const optionsId = useId()
  return (
    <div data-testid="map-pickers">
      <div className="grid grid-cols-2 gap-x-3 gap-y-1 sm:flex">
        <MapPicker label="State" value={p.state} options={[{ value: '', label: 'United States' }, ...p.states]} onPick={p.onState} />
        {p.counties.length ? <MapPicker label="County" value={p.county} options={[{ value: '', label: 'All counties' }, ...p.counties]} onPick={p.onCounty} /> : null}
        <MapPicker label="Year" help={p.yearHelp} value={p.year} options={[...p.years].reverse().map((y) => ({ value: y, label: y }))} onPick={p.onYear} />
      </div>
      <div className="mt-1 flex flex-wrap items-center gap-x-5 gap-y-1">
        <button type="button" aria-expanded={open} aria-controls={optionsId} onClick={() => setOpen((v) => !v)} className="min-h-11 text-[15px] font-semibold text-teal-800 hover:underline">
          {open ? 'Hide map options' : 'More map options'}
        </button>
        {p.years.length >= 2 ? (
          <button type="button" aria-pressed={p.playing} onClick={p.onPlay} className="inline-flex min-h-11 items-center gap-1.5 text-[15px] font-semibold text-teal-800 hover:underline">
            {p.playing ? <PauseIcon className="h-4 w-4" aria-hidden /> : <PlayIcon className="h-4 w-4" aria-hidden />}
            {p.playing ? 'Pause' : 'Play years'}
          </button>
        ) : null}
        {p.children}
      </div>
      <div id={optionsId} hidden={!open} className={open ? 'space-y-2 border-t border-slate-200 py-3' : ''}>
        {open ? <MapOptions {...p} /> : null}
      </div>
    </div>
  )
}
