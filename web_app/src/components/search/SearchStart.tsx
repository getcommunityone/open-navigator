import { Link } from 'react-router-dom'

/** Words that find records in most of the places we cover. */
const TRY = ['data centers', 'short-term rentals', 'zoning', 'property taxes', 'license plate readers']

/** The lookups a word search can't do: who governs a home, and figures rather than records (#4267). */
const LOOKUPS = [
  { to: '/who-governs', title: 'Who governs where I live', line: 'Whether your city, your town or your county makes the local decisions where you live.' },
  {
    to: '/data-explorer/map/us/2024/median_household_income',
    title: 'Explore community data',
    line: 'Census maps of income, housing and more, for any state or county.',
  },
  { to: '/where-towns-stand', title: 'Compare communities', line: 'Which way public speakers leaned, place by place.' },
]

/** What the Search page offers before a search. */
export default function SearchStart({ stateCode, city, onTry }: {
  stateCode?: string
  city?: string
  onTry: (words: string) => void
}) {
  const where = stateCode ? (city ? ` in ${city}, ${stateCode}` : ` in ${stateCode}`) : ''
  return (
    <section className="mb-6" aria-labelledby="search-start-h" data-testid="search-start">
      <h2 id="search-start-h" className="text-base font-semibold text-gray-900">
        Try a search{where}
      </h2>
      <div className="mt-2 flex flex-wrap gap-2">
        {TRY.map((words) => (
          <button
            key={words}
            type="button"
            onClick={() => onTry(words)}
            className="inline-flex min-h-[44px] items-center rounded-full border border-gray-300 bg-white px-4 text-sm font-medium text-gray-900 hover:border-teal-700 hover:bg-teal-50"
          >
            {words}
          </button>
        ))}
      </div>
      <h2 className="mt-6 text-base font-semibold text-gray-900">Look something up</h2>
      <ul className="mt-1 grid gap-x-8 sm:grid-cols-3">
        {LOOKUPS.map((l) => (
          <li key={l.to} className="border-b border-gray-200 sm:border-b-0">
            <Link to={l.to} className="group block py-3 no-underline">
              <span className="font-semibold text-teal-800 group-hover:underline">
                {l.title} <span aria-hidden="true">→</span>
              </span>
              <span className="mt-0.5 block text-sm text-gray-700">{l.line}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
