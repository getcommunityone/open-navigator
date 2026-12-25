// Local help at the end of a town's front page (#5248): shelter, food, health care and 211. Each count is the Community
// tab's own list (the same request), and each link opens that list. No name or address is printed here, so a shelter that
// keeps its address private stays private.
import { useRef } from 'react'
import { Link } from 'react-router-dom'
import { useQueries } from '@tanstack/react-query'
import { fetchHelpResources, type HelpResources, type HelpTag } from '../../api/homelessResources'
import type { PlaceIdentity } from '../../api/places'
import InlineSkeleton from '../../components/loading/InlineSkeleton'
import { useInViewOnce } from '../../components/matrix/hooks'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { townPath } from '../../utils/townPaths'

const KINDS: { tag: HelpTag; title: string; link: string }[] = [
  { tag: 'shelter', title: 'Shelter', link: 'See shelters' },
  { tag: 'food_pantry', title: 'Food', link: 'See food help' },
  { tag: 'health_care', title: 'Health care', link: 'See health care' },
]
const box = 'rounded-lg border border-gray-200 bg-white p-4'

/** "12 places on our list", or what we can honestly say without a count. */
// eslint-disable-next-line react-refresh/only-export-components
export function helpCountText(data: HelpResources | null, failed: boolean): string {
  if (failed) return 'The list could not be loaded right now.'
  if (!data?.available) return 'Our list is not available yet.'
  if (data.total === 0) return 'None on our list here yet.'
  return `${data.total.toLocaleString()} ${data.total === 1 ? 'place' : 'places'} on our list`
}

export default function TownLocalHelp({ place }: { place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'> }) {
  const ref = useRef<HTMLElement>(null)
  const near = useInViewOnce(ref, 0, '600px')
  const id = place.jurisdiction_id
  const lists = useQueries({
    queries: KINDS.map(({ tag }) => ({
      queryKey: ['homeless-resources', id, tag],
      queryFn: () => fetchHelpResources(id, tag),
      enabled: near,
      staleTime: 10 * 60_000,
      retry: 1,
    })),
  })
  return (
    <section ref={ref} className="mt-10 border-t-2 border-gray-900 pt-5" aria-labelledby="town-help" data-testid="town-local-help">
      <h2 id="town-help" className="text-xl font-bold text-gray-900">
        {PLAIN_NAMES.help} in {place.name}
      </h2>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {KINDS.map((k, i) => (
          <li key={k.tag} className={box}>
            <h3 className="text-base font-bold text-gray-900">{k.title}</h3>
            <p className="mt-0.5 text-sm text-gray-700">{lists[i]!.isPending ? <InlineSkeleton width="8em" /> : helpCountText(lists[i]!.data ?? null, lists[i]!.isError)}</p>
            <Link to={`${townPath(id, 'community')}?help=${k.tag}`} className="mt-2 inline-block font-semibold text-teal-800 hover:underline">
              {k.link} <span aria-hidden="true">→</span>
            </Link>
          </li>
        ))}
        <li className={box}>
          <h3 className="text-base font-bold text-gray-900">211</h3>
          <p className="mt-0.5 text-sm text-gray-700">A free call that connects you to local help.</p>
          <p className="mt-2 flex flex-wrap gap-x-4 font-semibold">
            <a href="tel:211" className="text-teal-800 hover:underline">
              Call 211
            </a>
            <a href="https://www.211.org" target="_blank" rel="noopener noreferrer" className="text-teal-800 hover:underline">
              211.org ↗
            </a>
          </p>
        </li>
      </ul>
    </section>
  )
}
