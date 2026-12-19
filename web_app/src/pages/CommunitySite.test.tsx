import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ClaimPanelView, CommunitySiteTakenDownView, CommunitySiteView, TAKEN_DOWN_FALLBACK, takenDownFromError } from './CommunitySite'
import { NOT_OFFICIAL, checkStatementDraft, governedLine, ineligibleLine, type CommunitySite } from '../lib/communitySites'

const community: CommunitySite = {
  place: {
    jurisdiction_id: 'lakeview_5100001', name: 'Lakeview', display_name: 'Lakeview', state_code: 'VA', state: 'Virginia',
    jurisdiction_type: 'city', jurisdiction_category: 'municipality', is_government: false, website_url: null,
  },
  kind: 'community',
  eligible: true,
  ineligible_reason: null,
  governing: {
    jurisdiction_id: 'example_county_51001', name: 'Example County', state_code: 'VA', state: 'Virginia',
    website_url: 'https://county.example.gov', governing_basis: 'county',
  },
  bodies: [{
    governing_body_id: 'g-board', body_name: 'Board of Supervisors', body_type: 'council', is_primary: true,
    meeting_count: 1, first_meeting_date: '2026-11-03', last_meeting_date: '2026-11-03', member_count: 1,
    members: [{
      body_membership_id: 'm1', person_id: 'p1', member_name: 'A. Supervisor', role: 'chair', role_title: 'Chair',
      district: null, start_date: null, end_date: null, is_current: true, source: 'officials',
    }],
    recent_speakers: [],
  }],
  recent_meetings: [{
    meeting_body_id: 'mb1', governing_body_id: 'g-board', body_name: 'Board of Supervisors',
    meeting_title: 'Board of Supervisors - Nov 3, 2026', meeting_date: '2026-11-03', video_url: null, event_meeting_id: 42,
  }],
  sources: [{ section: 'Place and who governs it', tables: ['public.jurisdictions'], updated_at: '2026-12-15T06:00:00Z' }],
}

const render = (data: CommunitySite) => renderToStaticMarkup(<MemoryRouter><CommunitySiteView data={data} /></MemoryRouter>)

describe('hosted community site (#2754)', () => {
  it('says it is not official and links the governing body first', () => {
    const html = render(community)
    expect(html.indexOf(NOT_OFFICIAL)).toBeLessThan(html.indexOf('<h1'))
    expect(html).toContain('It is governed by Example County.')
    expect(html).toContain('href="https://county.example.gov"')
    expect(html).toContain('A CommunityOne page about Lakeview')
    expect(html).not.toMatch(/official website of Lakeview/i)
  })

  it("shows the governing body's members and meetings under that body's name", () => {
    const html = render(community)
    expect(html).toContain('A. Supervisor')
    expect(html).toContain('href="/bodies/g-board"')
    expect(html).toContain('href="/meetings/42"')
    expect(html).toContain('Board of Supervisors · Nov 3, 2026')
  })

  it('links the governing body on our site when it has no website', () => {
    const html = render({ ...community, governing: { ...community.governing!, website_url: null } })
    expect(html).toContain('href="/jurisdiction/51001/meetings"')
  })

  it('shows empty states, never stand-in rows, when we hold nothing', () => {
    const html = render({ ...community, bodies: [], recent_meetings: [] })
    expect(html).toContain('No official on record. Contact Example County.')
    expect(html).toContain('No meetings on record yet.')
    expect(html).not.toContain('A. Supervisor')
  })

  it('says plainly when we do not know the governing body', () => {
    const data = { ...community, governing: null, bodies: [], recent_meetings: [] }
    expect(governedLine(data)).toBe("Lakeview has no government of its own, and we don't know yet which body governs it.")
    expect(render(data)).toContain('No official on record.</p>')
  })

  it('a government page names the place itself', () => {
    const gov: CommunitySite = {
      ...community, kind: 'government', place: { ...community.place, is_government: true },
      governing: { ...community.governing!, jurisdiction_id: 'lakeview_5100001', name: 'Lakeview', website_url: null },
    }
    expect(render(gov)).toContain('Lakeview is a local government.')
  })

  it('an ineligible place gets no site and no banner', () => {
    const html = render({
      ...community, eligible: false, ineligible_reason: 'has_website',
      place: { ...community.place, website_url: 'https://lakeview.example.gov' },
    })
    expect(html).toContain('has its own website')
    expect(html).toContain('href="https://lakeview.example.gov"')
    expect(html).not.toContain(NOT_OFFICIAL)
    expect(ineligibleLine({ ...community, ineligible_reason: 'not_a_census_place' })).toContain('Census places, towns, townships and counties')
    expect(ineligibleLine({ ...community, ineligible_reason: 'consolidated_city' })).toContain('merged city and county')
    expect(ineligibleLine({ ...community, ineligible_reason: 'inactive_census_place' })).toContain('inactive or as a placeholder')
  })
})

describe('a taken-down community page (#3912)', () => {
  const gone = (detail: unknown) => ({ response: { status: 410, data: { detail } } })

  it('reads a 410 as taken down, with the API message', () => {
    expect(takenDownFromError(gone({ hidden: true, message: 'This community page was taken down at a request.' }))).toEqual({
      taken_down: true,
      message: 'This community page was taken down at a request.',
    })
  })

  it('falls back to a plain message when the 410 carries none', () => {
    expect(takenDownFromError(gone(undefined))?.message).toBe(TAKEN_DOWN_FALLBACK)
    expect(takenDownFromError(gone({ hidden: true, message: '  ' }))?.message).toBe(TAKEN_DOWN_FALLBACK)
  })

  it('any other failure is not a takedown', () => {
    expect(takenDownFromError({ response: { status: 404, data: { detail: 'Not found' } } })).toBeNull()
    expect(takenDownFromError({ response: { status: 500 } })).toBeNull()
    expect(takenDownFromError(new Error('network'))).toBeNull()
    expect(takenDownFromError(undefined)).toBeNull()
  })

  it('shows only the message and a way home: no place name, no banner, no page content', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <CommunitySiteTakenDownView data={{ taken_down: true, message: TAKEN_DOWN_FALLBACK }} />
      </MemoryRouter>,
    )
    expect(html).toContain('data-testid="community-taken-down"')
    expect(html).toContain('Page taken down')
    expect(html).toContain(TAKEN_DOWN_FALLBACK)
    expect(html).toContain('href="/"')
    expect(html).not.toContain(NOT_OFFICIAL)
    expect(html).not.toContain('Who represents you')
  })
})

describe('From [government] (#3912)', () => {
  const government: CommunitySite = {
    ...community,
    kind: 'government',
    place: { ...community.place, is_government: true },
    from_government: {
      government_name: 'Lakeview',
      description: 'Town Hall is open weekdays 9 to 4.',
      links: [{ label: 'Agendas', url: 'https://lakeview.example.org/agendas' }],
      updated_at: '2026-12-16T12:00:00Z',
    },
  }

  it("shows the government's own words, labelled as theirs, after the page heading", () => {
    const html = render(government)
    expect(html).toContain('data-testid="from-government"')
    expect(html).toContain('From Lakeview')
    expect(html).toContain('Written by Lakeview, not by CommunityOne.')
    expect(html).toContain('Town Hall is open weekdays 9 to 4.')
    expect(html).toContain('href="https://lakeview.example.org/agendas"')
    expect(html.indexOf('<h1')).toBeLessThan(html.indexOf('From Lakeview'))
    // The record stays: the not-official banner and the sections are all still there.
    expect(html).toContain(NOT_OFFICIAL)
    expect(html).toContain('Board of Supervisors')
  })

  it('shows nothing when no verified claimant wrote a statement', () => {
    expect(render(community)).not.toContain('data-testid="from-government"')
    expect(render({ ...government, from_government: null })).not.toContain('From Lakeview')
  })
})

describe('claimant form (#3912)', () => {
  const claim = (status: 'pending' | 'verified' | 'rejected') => ({
    community_site_claim_id: 1, jurisdiction_id: 'x', status, verified_via: null, created_at: null, updated_at: null,
  })
  const view = (c: ReturnType<typeof claim> | null) =>
    renderToStaticMarkup(
      <ClaimPanelView claim={c} initial={{ description: 'Hello', links: [] }} onClaim={() => {}} onSave={() => {}} />,
    )

  it('offers a claim button when there is no claim, and no form', () => {
    const html = view(null)
    expect(html).toContain('Claim this page')
    expect(html).not.toContain('<form')
  })
  it('shows only the waiting words for a pending claim', () => {
    const html = view(claim('pending'))
    expect(html).toContain('waiting for review')
    expect(html).not.toContain('<form')
  })
  it('shows the form, with the saved description, for a verified claim', () => {
    const html = view(claim('verified'))
    expect(html).toContain('<form')
    expect(html).toContain('Hello')
    expect(html).toContain('https only')
  })
  it('checks a draft the way the API does', () => {
    expect(checkStatementDraft({ description: ' hi ', links: [{ label: '', url: '' }] })).toEqual({
      ok: true, body: { description: 'hi', links: [] },
    })
    expect(checkStatementDraft({ description: '', links: [{ label: 'A', url: 'http://a.gov' }] }).ok).toBe(false)
    expect(checkStatementDraft({ description: '', links: [{ label: 'A', url: '' }] }).ok).toBe(false)
    expect(checkStatementDraft({ description: 'x'.repeat(401), links: [] }).ok).toBe(false)
    expect(checkStatementDraft({ description: '', links: Array.from({ length: 6 }, () => ({ label: 'A', url: 'https://a.gov' })) }).ok).toBe(false)
  })
})
