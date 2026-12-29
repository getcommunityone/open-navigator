// The parts of a long meeting page, one tap away (#5569). Plain links to anchors on the page: nothing opens or hides.
export interface PagePart {
  id: string
  label: string
}

export default function OnThisPage({ parts }: { parts: readonly PagePart[] }) {
  if (parts.length < 2) return null
  return (
    <nav aria-label="On this page" className="mb-6 border-b border-stone-300" data-testid="on-this-page">
      <ul className="m-0 flex list-none flex-wrap gap-x-6 p-0">
        {parts.map((p) => (
          <li key={p.id}>
            <a href={`#${p.id}`} className="inline-flex min-h-[44px] items-center text-base font-semibold text-teal-800 hover:text-teal-950 hover:underline">
              {p.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  )
}
