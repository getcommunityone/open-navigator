import type { MeetingBody } from '../api/meetings'

interface BodyFilterViewProps {
  state: string
  city: string
  bodies: MeetingBody[] | undefined
  /** Chosen body_type, '' for all bodies. */
  value: string
  onChange: (bodyType: string) => void
}

/** "Body" select for a place's governing bodies (#2823). Each option shows its meeting count, the
 *  same count search gives for that body (#2866). Renders nothing without a state and city, or when
 *  the place has no bodies. */
export function BodyFilterView({ state, city, bodies, value, onChange }: BodyFilterViewProps) {
  if (!state || !city || !bodies || bodies.length === 0) return null
  return (
    <div>
      <label htmlFor="body-filter" className="block text-sm font-medium text-gray-700 mb-2">
        Body
      </label>
      <select
        id="body-filter"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
      >
        <option value="" className="text-gray-900">All bodies</option>
        {bodies.map((b) => (
          <option key={b.body_type} value={b.body_type} className="text-gray-900">
            {b.body_type_label} ({b.meetings.toLocaleString()})
          </option>
        ))}
      </select>
    </div>
  )
}
