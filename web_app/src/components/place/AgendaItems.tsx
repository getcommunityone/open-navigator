// What was on a meeting's agenda, in the agenda's own words (#5814): up to three items, so a card says what the meeting was
// about and not only that a file exists.
export default function AgendaItems({ items }: { items?: readonly string[] | null }) {
  if (!items || items.length === 0) return null
  return (
    <div className="mt-1.5 text-sm leading-snug text-gray-800" data-testid="agenda-items">
      <p className="m-0 text-xs font-semibold text-gray-600">On the agenda</p>
      <ul className="m-0 mt-0.5 list-disc space-y-0.5 pl-4">
        {items.map((item) => (
          <li key={item} className="line-clamp-2">{item}</li>
        ))}
      </ul>
    </div>
  )
}
