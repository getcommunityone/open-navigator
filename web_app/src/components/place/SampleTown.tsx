// The way to look around before choosing a town (#5601, from the prototype of 2026-12-29): one small card that opens a real
// town's page. The API picks the town (#5489). Its decisions and meetings are on that page, not here.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEditionSample } from '../../api/editions'
import { townPath } from '../../utils/townPaths'

export default function SampleTown() {
  const sample = useQuery({ queryKey: ['editions', 'sample'], queryFn: fetchEditionSample, staleTime: 60 * 60_000, retry: 1 })
  const id = sample.data?.jurisdiction_id
  const label = sample.data?.display_name
  // An example is an extra: while it loads, or when there is none, the page is simply the box that asks for a town.
  if (!id || !label) return null
  return (
    <section
      aria-labelledby="find-town-example"
      data-testid="find-town-example"
      className="mt-3.5 flex flex-col gap-4 rounded-xl border border-gray-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5"
    >
      <div>
        <h2 id="find-town-example" className="m-0 text-xl font-bold text-gray-900">
          Explore an example
        </h2>
        <p className="mt-1 text-base text-gray-900">{label} · Recorded council decisions and meetings.</p>
      </div>
      <Link
        to={townPath(id)}
        aria-label={`Browse example: ${label}`}
        className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-lg border border-teal-700 bg-white px-4 text-base font-bold text-teal-800 hover:bg-teal-50"
      >
        Browse example <span aria-hidden="true">›</span>
      </Link>
    </section>
  )
}
