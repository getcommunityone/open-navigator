import { useId } from 'react'
import type { LayerOption, ReadsLayer } from '../home/compareLayers'

interface Props {
  value: ReadsLayer
  options: readonly LayerOption[]
  onChange: (next: ReadsLayer) => void
}

/**
 * #3195: the home topic map's Compare menu in reads mode, beside the Question menu: Public comments, Official votes,
 * Officials vs. public and (on a topic with a survey measure) Survey, one layer at a time. A native select labelled
 * "Compare:", as the story maps' menu (#2038). An option with nothing to draw for the scope is disabled and its words say why
 * ("No colour without data", AGENTS.md). The caller keeps the choice in the URL (`?compare=`).
 */
export default function ReadsLayerMenu({ value, options, onChange }: Props) {
  const id = useId()
  return (
    <div className="topic-compare-menu inline-flex max-w-full flex-wrap items-center justify-end gap-x-2 gap-y-1 text-xs" data-testid="reads-layer-menu">
      <label htmlFor={`${id}-layer`} className="font-semibold text-stone-700">
        Compare:
      </label>
      <select id={`${id}-layer`} data-testid="reads-layer-select" className="folio-select max-w-full" value={value} onChange={(e) => onChange(e.target.value as ReadsLayer)}>
        {options.map((o) => (
          <option key={o.layer} value={o.layer} disabled={o.disabled}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}
