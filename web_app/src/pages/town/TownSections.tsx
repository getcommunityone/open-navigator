// The section pages of Your town (#4204): Meetings, Government, Show me my money and Community. Each is its own address
// inside TownLayout and holds one subject.
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchCountyOfficialContacts, fetchOfficialContacts, type OfficialContactsResponse, type OfficialMember } from '../../api/officialContacts'
import type { PlaceIdentity } from '../../api/places'
import { telHref } from '../../utils/officialScripts'
import { fetchLegislation, type LegislationItem } from '../../api/legislation'
import CommunityPageLink from '../../components/place/CommunityPageLink'
import PlaceGovernance from '../../components/bodies/PlaceGovernance'
import FollowTheMoney from '../../components/FollowTheMoney'
import MoneyGameModal from '../../components/MoneyGameModal'
import OpenPublicaMeetingsSection from '../../components/OpenPublicaMeetingsSection'
import ArchiveOrgMeetingsList from '../../components/place/ArchiveOrgMeetingsList'
import GiveLine from '../../components/actions/GiveLine'
import { OfficeContactLine, OfficialList } from '../../components/actions/OfficialActions'
import TownFollow from '../../components/place/TownFollow'
import TownComingUp from '../../components/place/TownComingUp'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import GetHelpHere from '../../components/place/GetHelpHere'
import PastRecordings from '../../components/place/PastRecordings'
import PlaceMoneyAndTalk from '../../components/place/PlaceMoneyAndTalk'
import { ResidentMoneyPrograms } from '../../components/place/ResidentMoneyPrograms'
import PlacesOfWorship from '../../components/place/PlacesOfWorship'
import MeetingHighlights from '../../components/place/MeetingHighlights'
import OfficialVotes from '../../components/place/OfficialVotes'
import PlaceDecisionsList from '../../components/place/PlaceDecisionsList'
import RequestArguments from '../../components/place/RequestArguments'
import { useMeetingHighlights } from '../../hooks/useMeetingHighlights'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import TownDocuments from '../MeetingDocuments'
import { useScrollToHash } from '../../hooks/useScrollToHash'
import { townLabel, useTown } from './TownLayout'
import SectionHero from './SectionHero'
import { storyPicture } from '../../utils/storyPictures'
import { formatRelativeDate } from '../../utils/relativeDate'
import { PLAIN_NAMES } from '../../utils/plainNames'

function SectionTitle({ children }: { children: React.ReactNode }) {
  return <h1 className="text-3xl font-bold text-gray-900">{children}</h1>
}

export function TownMeetings() {
  const [params] = useSearchParams()
  // Links shared before #4204 opened "Get help here" on this address; it is on Community now.
  const help = params.get('help')
  return help ? <Navigate to={`../community?help=${encodeURIComponent(help)}`} relative="path" replace /> : <MeetingsPage />
}

function MeetingsPage() {
  const place = useTown()
  const data = useMeetingHighlights({ jurisdictionId: place.jurisdiction_id })
  useDocumentTitle(`Meetings: ${townLabel(place)}`)
  // A meeting page with no file links to `#documents` here (#5714): go there once the lists above it have arrived.
  useScrollToHash(!data.recentPending && !data.lensesPending)
  const none =
    !data.lensesPending &&
    !data.lensesError &&
    !data.recentPending &&
    !data.recentError &&
    data.recentMeetings.length === 0 &&
    ['contested', 'flags'].every((id) => !data.lensById[id] || data.lensById[id]!.cards.length === 0)
  const leadMeeting = data.recentMeetings[0]
  const leadMeetingPic = leadMeeting
    ? storyPicture({ title: leadMeeting.title ?? '', source_kind: 'meeting', subject: null })
    : 'public-meeting'
  return (
    <div data-testid="town-meetings">
      <SectionTitle>Meetings in {place.name}</SectionTitle>
      <div className="mt-3 grid gap-6 lg:mt-5 lg:grid-cols-[2fr_1fr] lg:items-start">
        <div className="order-2 min-w-0 lg:order-1">
          <div className="hidden lg:block">
            <SectionHero
              picture={leadMeetingPic}
              kicker="Latest meeting"
              title={leadMeeting?.title ?? `Public meetings in ${place.name}`}
              meta={leadMeeting?.date ? formatRelativeDate(leadMeeting.date) : 'Upcoming agendas, recordings and transcripts.'}
              to={leadMeeting?.meeting_id ? `/meetings/${leadMeeting.meeting_id}` : undefined}
              actionLabel={leadMeeting?.meeting_id ? 'Open meeting details' : undefined}
              testId="meetings-hero"
            />
          </div>
          {/* The latest list reaches back 180 days; a place recorded only before that still has recordings (#4221). */}
          {none && (
            <PastRecordings
              jurisdictionId={place.jurisdiction_id}
              placeName={place.name}
              fallback={
                <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-recorded-meetings">
                  {place.jurisdiction_type === 'county'
                    ? `No recorded meetings of ${place.name}’s own government yet.`
                    : `No recorded meetings for ${place.name} yet.`}
                </p>
              }
            />
          )}
          {data.recentPending && (
            <div className="mt-6">
              <PanelSkeleton what="the latest meetings" minHeight={420} />
            </div>
          )}
          <MeetingHighlights data={data} placeLabel={place.name} quietWhenEmpty />
          {/* #5714: the newest agendas and minutes, open, before the long lists. */}
          <TownDocuments jurisdictionId={place.jurisdiction_id} />
          {/* #5402: the searchable list sits above the long list of decided items, so a reader can reach it. */}
          <div className="mt-10">
            <OpenPublicaMeetingsSection jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          </div>
          <RequestArguments jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          <PlaceDecisionsList jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          <ArchiveOrgMeetingsList jurisdictionId={place.jurisdiction_id} placeName={place.name} />
        </div>
        <aside className="order-1 min-w-0 space-y-6 lg:order-2">
          {/* #4400: the next meetings, each with Add to calendar. */}
          <TownComingUp place={place} />
          <TownFollow place={place} kind="follow" />
        </aside>
      </div>
    </div>
  )
}

const LAWS_SHOWN = 10

function lawDate(iso: string | null): string | null {
  if (!iso) return null
  const d = new Date(`${iso}T00:00:00`)
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export function LocalLaws({ items, total, placeName }: { items: LegislationItem[]; total: number; placeName: string }) {
  if (total === 0 || items.length === 0) return null
  return (
    <section className="mt-10" aria-labelledby="local-laws" data-testid="local-laws">
      <h2 id="local-laws" className="text-2xl font-bold text-gray-900">
        Local laws
      </h2>
      <p className="mt-1 text-sm text-gray-600">
        {items.length < total
          ? `The ${items.length} newest of ${total.toLocaleString()} ordinances and resolutions on file for ${placeName}.`
          : `${total.toLocaleString()} ${total === 1 ? 'ordinance or resolution' : 'ordinances and resolutions'} on file for ${placeName}.`}
      </p>
      <ul className="mt-3 divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white">
        {items.map((i) => {
          const title = `${i.identifier}: ${i.title}`
          const isExternal = /^https?:\/\//.test(i.url ?? '')
          const meta = [i.status ? i.status.charAt(0).toUpperCase() + i.status.slice(1) : null, lawDate(i.final_action_date ?? i.introduced_date)]
            .filter(Boolean)
            .join(' · ')
          return (
            <li key={i.legislative_item_id} className="px-4 py-3">
              {/* A resolution we hold no page for has no address (#5628). */}
              {isExternal || !i.url ? (
                <span className="font-medium text-gray-900">{title}</span>
              ) : (
                <Link to={i.url} className="font-medium text-gray-900 hover:underline">
                  {title}
                </Link>
              )}
              {(meta || isExternal) && (
                <p className="text-sm text-gray-600">
                  {meta}
                  {meta && isExternal ? ' · ' : null}
                  {isExternal && i.url && (
                    <a href={i.url} target="_blank" rel="noopener noreferrer" className="text-teal-800 underline hover:text-teal-900">
                      View the source
                    </a>
                  )}
                </p>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/**
 * Who the contact lists cover: a county by its officers, a city or town by its name. A town that shares its name with a city
 * has none here: the names on file are the city's. Nor has any other kind of place.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function contactLevel(place: Pick<PlaceIdentity, 'jurisdiction_type' | 'shares_city_name'>): 'city' | 'county' | null {
  if (place.jurisdiction_type === 'county') return 'county'
  const named = place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town'
  return named && !place.shares_city_name ? 'city' : null
}

/**
 * What the Government page ends in: call or email an official, at the official address on record. The reader's own phone or
 * mail app opens it; the site sends nothing. Council members we hold no phone or email for are named above it (#5794). Not drawn when we hold neither.
 */
export function ContactOfficials({ contacts, place }: { contacts: OfficialContactsResponse; place: Pick<PlaceIdentity, 'name' | 'state_code'> }) {
  const { officials } = contacts
  const office = contacts.office_contact ?? null
  const members = contacts.members ?? []
  const canContact = officials.length > 0 || Boolean(telHref(office?.phone)) || Boolean(office?.email)
  if (!contacts.available || (!canContact && members.length === 0)) return null
  const council = members.length > 0 && <CouncilMembers members={members} />
  if (!canContact) return council || null
  return (
    <>
      {council}
      <section className="mt-12 border-t-2 border-gray-900 pt-6" aria-labelledby="contact-officials" data-testid="contact-officials">
        <h2 id="contact-officials" className="mb-3 text-2xl font-bold text-gray-900">
          Contact your officials
        </h2>
        {officials.length > 0 ? (
          // The list's own styles belong to the data story pages, so its spacing is set here.
          <div className="[&_.np-item]:border-b [&_.np-item]:border-gray-200 [&_.np-item]:py-4 [&_.np-item]:last:border-b-0 [&_.np-name]:font-semibold [&_.np-name]:text-gray-900 [&_.up-meta]:mb-2 [&_.up-meta]:break-words [&_.up-meta]:text-sm [&_.up-meta]:text-gray-600">
            <OfficialList officials={officials} topic="" stateCode={place.state_code ?? ''} city={place.name} subject="a local issue" />
          </div>
        ) : (
          <OfficeContactLine contact={office} city={place.name} />
        )}
      </section>
    </>
  )
}

/** Who sits on the council, as the government's own website lists them (#5794), or a mayor from an outside list, credited (#5934). */
function CouncilMembers({ members }: { members: OfficialMember[] }) {
  const site = members.find((m) => m.contact_url)?.contact_url
  return (
    <section className="border-t-2 border-gray-900 pt-6" aria-labelledby="council-members" data-testid="council-members">
      <h2 id="council-members" className="mb-3 text-2xl font-bold text-gray-900">
        Who represents you
      </h2>
      <ul className="divide-y divide-gray-200">
        {members.map((m) => (
          <li key={m.official_id} className="py-3">
            <p className="font-semibold text-gray-900">{m.name}</p>
            {m.office && <p className="text-sm text-gray-600">{m.office}</p>}
            {m.source_name && <p className="text-sm text-gray-600">Source: {m.source_name}</p>}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-sm text-gray-600">
        We have no official phone or email for {members.length === 1 ? 'this official' : 'these officials'}.
        {site && (
          <>
            {' '}
            <a href={site} target="_blank" rel="noopener noreferrer" className="text-teal-800 underline hover:text-teal-900">
              Visit the government&apos;s website
            </a>
          </>
        )}
      </p>
    </section>
  )
}

export function TownGovernment() {
  const place = useTown()
  useDocumentTitle(`Government: ${townLabel(place)}`)
  const laws = useQuery({
    queryKey: ['town', 'laws', place.jurisdiction_id],
    queryFn: () => fetchLegislation({ jurisdiction_id: place.jurisdiction_id, limit: LAWS_SHOWN }),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const level = contactLevel(place)
  const contacts = useQuery({
    queryKey: ['officials', 'contacts', level, place.state_code, place.name],
    queryFn: () => (level === 'county' ? fetchCountyOfficialContacts : fetchOfficialContacts)(place.state_code!, place.name),
    enabled: Boolean(level && place.state_code),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  const leadLaw = laws.data?.items[0]
  const leadLawUrl = leadLaw?.url ?? ''
  const leadLawMeta = leadLaw
    ? [leadLaw.status ? leadLaw.status.charAt(0).toUpperCase() + leadLaw.status.slice(1) : null, lawDate(leadLaw.final_action_date ?? leadLaw.introduced_date)]
        .filter(Boolean)
        .join(' · ')
    : null
  return (
    <div data-testid="town-government">
      <div className="mb-6">
        <SectionTitle>Government in {place.name}</SectionTitle>
      </div>
      <div className="grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
        <div className="min-w-0">
          {leadLaw ? (
            <SectionHero
              picture="laws"
              kicker="Latest local law"
              title={`${leadLaw.identifier}: ${leadLaw.title}`}
              meta={leadLawMeta}
              to={/^https?:\/\//.test(leadLawUrl) ? undefined : leadLawUrl}
              externalHref={/^https?:\/\//.test(leadLawUrl) ? leadLawUrl : undefined}
              actionLabel={/^https?:\/\//.test(leadLawUrl) ? 'View the source' : 'Read details'}
              testId="government-hero"
            />
          ) : (
            <SectionHero
              picture="city-hall"
              kicker="Local government"
              title={`Who governs ${place.name}`}
              meta="Council, boards, ordinances and public records on file."
              to="/who-governs"
              actionLabel="Look up by ZIP code"
              testId="government-hero"
            />
          )}
          <OfficialVotes key={place.jurisdiction_id} jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          <div className="mt-10">
            <PlaceGovernance jurisdictionId={place.jurisdiction_id} />
          </div>
          {laws.data && <LocalLaws items={laws.data.items} total={laws.data.total} placeName={place.name} />}
          <PlaceMoneyAndTalk jurisdictionId={place.jurisdiction_id} placeName={place.name} />
        </div>
        <aside className="min-w-0 space-y-6">
          <div className="rounded-xl border border-gray-200 bg-white p-5">
            <p className="text-sm text-gray-700">
              Not sure who makes the decisions where you live?{' '}
              <Link to="/who-governs" className="font-semibold text-teal-800 underline">
                Look it up by ZIP code
              </Link>
            </p>
            <CommunityPageLink jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          </div>
          {contacts.data && (
            <div className="space-y-8 [&>section]:mt-0">
              <ContactOfficials contacts={contacts.data} place={place} />
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}

export function TownMoney() {
  const place = useTown()
  useDocumentTitle(`${PLAIN_NAMES.taxes}: ${townLabel(place)}`)
  const isCounty = place.jurisdiction_type === 'county'
  // Tax rates are looked up by name. Under a name a city also has, the steps start by asking where home is.
  const isCity = contactLevel(place) === 'city'
  return (
    <div data-testid="town-money">
      <SectionTitle>{PLAIN_NAMES.taxes}</SectionTitle>
      <div className="mt-6 grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
        <div className="min-w-0">
          <SectionHero
            picture="budget-and-taxes"
            kicker="Budgets & taxes"
            title={`Where taxes go in ${place.name}`}
            meta="See what you pay, where it goes and what it means for your grandkids."
            testId="money-hero"
          />
          <div className="mt-6">
            <MoneyGameModal
              key={place.jurisdiction_id}
              inline
              open
              onClose={() => undefined}
              stateCode={isCounty || isCity ? (place.state_code ?? undefined) : undefined}
              city={isCity ? place.name : undefined}
              county={isCounty ? place.name : (place.county_name ?? undefined)}
              requestedLabel={isCounty || isCity ? place.name : undefined}
            />
          </div>
          <section className="mt-10" aria-labelledby="money-moves">
            <h2 id="money-moves" className="mb-3 text-2xl font-bold text-gray-900">
              {PLAIN_NAMES.spending}
            </h2>
            <FollowTheMoney embedded jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          </section>
          <ResidentMoneyPrograms jurisdictionId={place.jurisdiction_id} placeName={place.name} mode="money" />
        </div>
        <aside className="min-w-0 space-y-6">
          <div className="rounded-xl border border-gray-200 bg-white p-5 text-sm text-gray-700">
            <p className="font-semibold text-gray-900">Compare spending & talk</p>
            <p className="mt-1">
              See how {place.name}’s budget lines up with what came up in recent public meetings on the{' '}
              <Link to="../government" relative="path" className="font-semibold text-teal-800 underline">
                Government tab
              </Link>.
            </p>
          </div>
          <TownFollow place={place} kind="follow" />
        </aside>
      </div>
      <GiveLine lead="Was this useful?" action="" topic="" stateCode={place.state_code ?? null} />
    </div>
  )
}

/** Where to find shelter, food and care. Never an ask for money here: the reader may need help now (#4288). */
export function TownCommunity() {
  const place = useTown()
  useDocumentTitle(`Community: ${townLabel(place)}`)
  return (
    <div data-testid="town-community">
      <div className="mb-6">
        <SectionTitle>Community in {place.name}</SectionTitle>
      </div>
      <div className="grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
        <div className="min-w-0">
          <SectionHero
            picture="shelters"
            kicker="Local help & community"
            title={`Community resources in ${place.name}`}
            meta="Shelter, food, health care and community organizations nearby."
            testId="community-hero"
          />
          <div className="mt-6">
            <GetHelpHere jurisdictionId={place.jurisdiction_id} placeName={place.name} />
          </div>
        </div>
        <aside className="min-w-0 space-y-6">
          <PlacesOfWorship jurisdictionId={place.jurisdiction_id} placeName={place.name} />
        </aside>
      </div>
    </div>
  )
}
