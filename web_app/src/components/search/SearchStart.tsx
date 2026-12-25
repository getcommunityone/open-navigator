/** Words that find records in most of the places we cover. */
const TRY = ['data centers', 'short-term rentals', 'zoning', 'property taxes', 'license plate readers']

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
    </section>
  )
}
