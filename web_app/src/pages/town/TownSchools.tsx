// The Schools tab of Your town (#4221): the districts that run public schools here, their board meetings, and the schools.
// Offices and buildings only: no student is named anywhere on it.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { PlaceSchools, School, SchoolDistrict } from '../../api/placeSchools'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import TownFollow from '../../components/place/TownFollow'
import { usePlaceSchools } from '../../hooks/usePlaceSchools'
import { telHref } from '../../utils/officialScripts'
import { shortDate, townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'
import SectionHero from './SectionHero'

const FIRST = 30
const isWeb = (url: string | null | undefined): url is string => /^https?:\/\//i.test(url ?? '')
const count = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`

export function DistrictCard({ d, own }: { d: SchoolDistrict; own: boolean }) {
  return (
    <li className="rounded-lg border border-gray-200 bg-white p-5">
      <h3 className="text-xl font-bold text-gray-900">
        {own ? d.name : (
          <Link to={townPath(d.jurisdiction_id)} className="hover:underline">
            {d.name}
          </Link>
        )}
      </h3>
      <p className="mt-1 text-gray-700">{count(d.schools, 'school', 'schools')}</p>
      <p className="mt-2 text-gray-700">
        {d.meetings > 0 ? (
          <>
            <Link to={townPath(d.jurisdiction_id, 'meetings')} className="font-semibold text-teal-800 underline">
              {count(d.meetings, 'recorded board meeting', 'recorded board meetings')}
            </Link>
            {d.last_meeting_date && `, the latest from ${shortDate(d.last_meeting_date)}`}
          </>
        ) : (
          'We have no recorded board meetings for this district yet.'
        )}
      </p>
      {isWeb(d.website_url) && (
        <a href={d.website_url} target="_blank" rel="noopener noreferrer" className="mt-2 inline-block py-1 font-semibold text-teal-800 underline">
          District website
        </a>
      )}
    </li>
  )
}

/** `runBy` is the operator's name, or undefined on the operator's own page. */
function SchoolRow({ s, runBy }: { s: School; runBy?: string | null }) {
  const tel = telHref(s.phone)
  return (
    <li className="px-4 py-4">
      <h3 className="font-bold text-gray-900">{s.name}</h3>
      <p className="text-sm text-gray-700">{[s.address, [s.city, s.zip].filter(Boolean).join(' ')].filter(Boolean).join(', ')}</p>
      {runBy && <p className="text-sm text-gray-600">Run by {runBy}{s.is_charter ? ' (charter school)' : ''}</p>}
      <p className="mt-1 flex flex-wrap gap-x-5 text-sm font-semibold">
        {tel && (
          <a href={tel} className="py-1 text-teal-800 underline">
            {s.phone}
          </a>
        )}
        {isWeb(s.website_url) && (
          <a href={s.website_url} target="_blank" rel="noopener noreferrer" className="py-1 text-teal-800 underline">
            Website
          </a>
        )}
      </p>
    </li>
  )
}

export function SchoolsBody({ data, place }: { data: PlaceSchools; place: { jurisdiction_id: string; name: string; jurisdiction_type: string } }) {
  const [all, setAll] = useState(false)
  const ownDistrict = place.jurisdiction_type === 'school_district'
  // The federal list calls a district "Tuscaloosa City", which reads as the city's government, so its page's name is used.
  const districtNames = new Map(data.districts.map((d) => [d.jurisdiction_id, d.name]))
  const shown = all ? data.schools : data.schools.slice(0, FIRST)
  if (data.schools.length === 0)
    return (
      <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-schools">
        We have no public schools on file for {place.name}.
      </p>
    )
  const leadDistrict = [...data.districts].sort((a, b) => (b.meetings - a.meetings) || (b.schools - a.schools))[0]
  const leadMeta = leadDistrict
    ? [
        count(leadDistrict.schools, 'school', 'schools'),
        leadDistrict.meetings > 0 ? count(leadDistrict.meetings, 'recorded board meeting', 'recorded board meetings') : null,
        leadDistrict.last_meeting_date ? `Latest ${shortDate(leadDistrict.last_meeting_date)}` : null,
      ]
        .filter(Boolean)
        .join(' · ')
    : `${count(data.schools.length, 'public school', 'public schools')} on file`

  return (
    <div className="mt-6 grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
      <div className="min-w-0">
        <SectionHero
          picture="schools"
          kicker={leadDistrict ? 'School district' : 'Public schools'}
          title={leadDistrict ? leadDistrict.name : `Public schools in ${place.name}`}
          meta={leadMeta}
          to={leadDistrict && leadDistrict.jurisdiction_id !== place.jurisdiction_id ? townPath(leadDistrict.jurisdiction_id) : undefined}
          externalHref={leadDistrict && isWeb(leadDistrict.website_url) ? leadDistrict.website_url : undefined}
          actionLabel={
            leadDistrict
              ? leadDistrict.jurisdiction_id !== place.jurisdiction_id
                ? 'Open district page'
                : isWeb(leadDistrict.website_url)
                  ? 'District website'
                  : undefined
              : undefined
          }
          testId="schools-hero"
        />
        <section className="mt-8" aria-labelledby="schools">
          <h2 id="schools" className="text-2xl font-bold text-gray-900">
            {count(data.schools.length, 'public school', 'public schools')}
          </h2>
          <ul className="mt-3 divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white sm:grid sm:grid-cols-2 sm:divide-y-0" data-testid="town-school-list">
            {shown.map((s) => (
              <SchoolRow key={s.ncessch} s={s} runBy={ownDistrict ? undefined : (districtNames.get(s.school_district_jurisdiction_id ?? '') ?? s.district_name)} />
            ))}
          </ul>
          {shown.length < data.schools.length && (
            <button type="button" onClick={() => setAll(true)} className="mt-3 rounded-full border border-gray-400 bg-white px-5 py-2 font-semibold text-gray-900 hover:bg-gray-50">
              Show all {data.schools.length.toLocaleString()}
            </button>
          )}
          <p className="mt-4 text-sm text-gray-600" data-testid="schools-source">
            From the federal directory of public schools (NCES){data.school_year ? `, ${data.school_year} school year` : ''}.
            {(place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town') &&
              ` Listed by street address, so a few may be just outside ${place.name}, and a few that serve it may be missing.`}{' '}
            Private schools are not in it.
          </p>
        </section>
      </div>
      <aside className="min-w-0">
        {data.districts.length > 0 && (
          <section aria-labelledby="districts">
            <h2 id="districts" className="text-xl font-bold text-gray-900">
              {data.districts.length === 1 ? 'School district' : 'School districts'}
            </h2>
            <ul className="mt-3 space-y-4" data-testid="town-districts">
              {data.districts.map((d) => (
                <DistrictCard key={d.jurisdiction_id} d={d} own={d.jurisdiction_id === place.jurisdiction_id} />
              ))}
            </ul>
          </section>
        )}
      </aside>
    </div>
  )
}

export default function TownSchools() {
  const place = useTown()
  const { data, isPending, isError, refetch } = usePlaceSchools(place.jurisdiction_id)
  useDocumentTitle(`Schools: ${townLabel(place)}`)
  return (
    <div data-testid="town-schools">
      <h1 className="text-3xl font-bold text-gray-900">
        {place.jurisdiction_type === 'school_district' ? `Schools of ${place.name}` : `Schools in ${place.name}`}
      </h1>
      {isPending && <PanelSkeleton what="schools" minHeight={320} />}
      {isError && <LoadError what="schools" onRetry={() => void refetch()} />}
      {data && <SchoolsBody data={data} place={place} />}
      <TownFollow place={place} kind="follow" />
    </div>
  )
}
