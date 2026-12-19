/**
 * Free hosted community sites (#2754): types for GET /api/community-sites/{id} and the plain words the page shows.
 * Every figure and name comes from the API; nothing here invents a body, a member or a meeting (CLAUDE.md, No
 * Fabricated Data). Design: web_docs/docs/development/hosted-community-websites-design.md.
 */
import type { GoverningBody } from './governingBodies'

export type IneligibleReason =
  | 'not_a_census_place'
  | 'statistical_subdivision'
  | 'consolidated_city'
  | 'inactive_census_place'
  | 'has_website'

export interface SitePlace {
  jurisdiction_id: string
  name: string
  display_name: string
  state_code: string
  state: string | null
  jurisdiction_type: string
  jurisdiction_category: string | null
  is_government: boolean
  website_url: string | null
}

export interface GoverningLink {
  jurisdiction_id: string
  name: string
  state_code: string | null
  state: string | null
  website_url: string | null
  governing_basis: string | null
}

export interface SiteMeeting {
  meeting_body_id: string
  governing_body_id: string
  body_name: string
  meeting_title: string | null
  meeting_date: string | null
  video_url: string | null
  event_meeting_id: number | null
}

export interface SiteSource {
  section: string
  tables: string[]
  updated_at: string | null
}

/** One of the government's own links (#3912). */
export interface StatementLink {
  label: string
  url: string
}

/** "From [government]" (#3912): the government's own words, written under a verified claim, shown apart from the record. */
export interface GovernmentStatement {
  government_name: string
  description: string | null
  links: StatementLink[]
  updated_at: string | null
}

export interface CommunitySite {
  place: SitePlace
  kind: 'community' | 'government'
  eligible: boolean
  ineligible_reason: IneligibleReason | null
  governing: GoverningLink | null
  bodies: GoverningBody[]
  recent_meetings: SiteMeeting[]
  sources: SiteSource[]
  /** Null (or absent) unless a verified claimant wrote it. */
  from_government?: GovernmentStatement | null
}

export const NOT_OFFICIAL = 'This is not an official government website.'

/** The place's name with its state: "Lakeview, VA". */
export function placeName(p: Pick<SitePlace, 'display_name' | 'state_code'>): string {
  return [p.display_name, p.state_code].filter(Boolean).join(', ')
}

/** The sentence after the banner: who actually governs the place, in plain words. */
export function governedLine(site: Pick<CommunitySite, 'kind' | 'place' | 'governing'>): string {
  const name = site.place.display_name
  if (site.kind === 'government') return `${name} is a local government. This page is a CommunityOne page about it.`
  if (!site.governing) return `${name} has no government of its own, and we don't know yet which body governs it.`
  return `${name} has no government of its own. It is governed by ${site.governing.name}.`
}

/** Why an ineligible place has no hosted page. */
export function ineligibleLine(site: Pick<CommunitySite, 'ineligible_reason' | 'place'>): string {
  const name = site.place.display_name
  switch (site.ineligible_reason) {
    case 'has_website':
      return `${name} has its own website, so we don't host a page for it.`
    case 'consolidated_city':
      return `${name} is part of a merged city and county government, which has its own page.`
    case 'statistical_subdivision':
      return `${name} is an area the Census draws for counting, not a town, so we don't host a page for it.`
    case 'inactive_census_place':
      // #3911: Census FUNCSTAT I (inactive) or F (fictitious).
      return `The Census lists ${name} as inactive or as a placeholder, not a community, so we don't host a page for it.`
    default:
      return `We host pages only for Census places, towns, townships and counties. ${name} is not one of them.`
  }
}

/** The body whose members answer "who represents you": the primary body, else none. */
export function primaryBody(bodies: GoverningBody[]): GoverningBody | null {
  return bodies.find((b) => b.is_primary) ?? null
}

/** The heading of the government's own section: "From Testville". */
export function fromGovernmentHeading(st: Pick<GovernmentStatement, 'government_name'>): string {
  return `From ${st.government_name}`
}

/** Limits the API enforces on a statement (api/routes/community_site_claims.py); the form checks them first. */
export const STATEMENT_DESCRIPTION_MAX = 400
export const STATEMENT_LINKS_MAX = 5

/** My claim on a page: GET/POST /api/community-sites/{id}/claim (#3912). */
export interface SiteClaim {
  community_site_claim_id: number
  jurisdiction_id: string
  status: 'pending' | 'verified' | 'rejected'
  verified_via: string | null
  created_at: string | null
  updated_at: string | null
}

export interface StatementDraft {
  description: string
  links: { label: string; url: string }[]
}

/** Checks a draft the way the API will. Returns the body to send, or a plain-words error. Never edits what was typed beyond trimming. */
export function checkStatementDraft(
  draft: StatementDraft,
): { ok: true; body: { description: string | null; links: StatementLink[] } } | { ok: false; error: string } {
  const description = draft.description.trim()
  if (description.length > STATEMENT_DESCRIPTION_MAX) {
    return { ok: false, error: `The description can be at most ${STATEMENT_DESCRIPTION_MAX} characters.` }
  }
  const links: StatementLink[] = []
  for (const l of draft.links) {
    const label = l.label.trim()
    const url = l.url.trim()
    if (!label && !url) continue
    if (!label || !url) return { ok: false, error: 'Each link needs both a label and an address.' }
    if (!/^https:\/\/[^\s/]+\.[^\s/]+/i.test(url)) return { ok: false, error: 'Links must start with https://.' }
    links.push({ label, url })
  }
  if (links.length > STATEMENT_LINKS_MAX) return { ok: false, error: `Add at most ${STATEMENT_LINKS_MAX} links.` }
  return { ok: true, body: { description: description || null, links } }
}

/** Plain words for each claim state; null when there is no claim yet. */
export function claimStatusLine(claim: Pick<SiteClaim, 'status'> | null): string {
  if (!claim) return 'Are you an official of this government? Claim this page to add its own words and links.'
  if (claim.status === 'verified') return 'Your claim is verified. What you save is shown on the page as written by the government.'
  if (claim.status === 'rejected') return 'This claim was not accepted.'
  return "Your claim is waiting for review. We couldn't match your sign-in address to a current official."
}
