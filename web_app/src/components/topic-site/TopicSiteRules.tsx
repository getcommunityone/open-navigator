import { useQuery } from '@tanstack/react-query'
import { fetchRuleAreas, type RulePlace } from '../../api/rentalRules'
import { safeUrl } from '../../api/homelessResources'
import type { TopicSite } from '../../topicSites/topicSites'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import RulesLayerFrame from '../stance/RulesLayerFrame'
import { StateLinks } from './TopicSiteState'

/** One place's rules in words, area by area, for a reader who can't use the map. The law's own section stands beside each. */
function RuleList({ place }: { place: RulePlace }) {
  return (
    <section className="mt-8" aria-label={`The rules in ${place.jurisdiction_name}`}>
      <h2 className="text-xl font-bold text-gray-900">The rules in {place.jurisdiction_name}</h2>
      <dl className="mt-3 divide-y divide-gray-200 border-y border-gray-200">
        {place.areas.map((a) => {
          const url = safeUrl(a.law_url)
          return (
            <div key={a.place_law_area_id} className="py-4">
              <dt className="text-base font-bold text-gray-900">{a.area_name ? `${a.area_label}: ${a.area_name}` : a.area_label}</dt>
              <dd className="mt-1 text-base text-gray-800">
                {a.rule_text} {a.limit_text}
                <span className="mt-1 block text-sm text-gray-600">
                  {url ? <a href={url} className="text-teal-800 underline underline-offset-2">{a.section_cite}</a> : a.section_cite}
                </span>
              </dd>
            </div>
          )
        })}
      </dl>
      <p className="mt-3 text-sm text-gray-600">Our reading of the law, not legal advice. Check with {place.jurisdiction_name} before you rent.</p>
    </section>
  )
}

/** The rules page (#5254): what each ordinance we have read in the state says, on the story's own map and then in words. */
export default function TopicSiteRules({ site, sectionId, stateCode, city }: { site: TopicSite; sectionId: string; stateCode: string | null | undefined; city: string | null | undefined }) {
  const q = useQuery({ queryKey: ['rental-rule-areas', stateCode], queryFn: () => fetchRuleAreas(stateCode!), enabled: Boolean(stateCode), staleTime: 30 * 60_000, retry: 1 })
  const name = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null
  const places = (q.data?.places ?? []).filter((p) => p.areas.length > 0)
  const cityRead = !city || places.some((p) => p.jurisdiction_name.toLowerCase() === city.toLowerCase())
  return (
    <div className="mt-8" data-testid="topic-site-rules">
      {!stateCode && <p className="text-base text-gray-700">Each town sets its own rules. Choose a state to see the ones we have read.</p>}
      {stateCode && q.isPending && <PanelSkeleton what="the rules" minHeight={320} />}
      {stateCode && q.isError && <LoadError what="the rules" onRetry={() => void q.refetch()} />}
      {/* `available: false` is "we don't hold the rules table", not "we read no law here". */}
      {q.data && !q.data.available && <p className="text-base text-gray-700">No data available.</p>}
      {q.data?.available && places.length === 0 && <p className="text-base text-gray-700">We haven’t read a town’s short-term rental law in {name} yet.</p>}
      {q.data?.available && places.length > 0 && (
        <>
          {!cityRead && <p className="mb-6 text-base text-gray-700">We haven’t read {city}’s short-term rental law yet. Here is what we have read in {name}.</p>}
          <div className="folio stance-game stance-story topic-story topic-site-panels" data-mode="stacked" style={HOUSE_STYLE}>
            <RulesLayerFrame places={places} scopeLabel={name!} controls={null} />
          </div>
          {places.map((p) => <RuleList key={p.jurisdiction_id} place={p} />)}
        </>
      )}
      <StateLinks site={site} section={sectionId} except={stateCode} />
    </div>
  )
}
