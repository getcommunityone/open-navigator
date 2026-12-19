import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { initials, memberCards, type BodyMember, type GoverningBody, type JurisdictionBodies } from '../../lib/governingBodies'
import MemberCards from './MemberCards'

const m = (over: Partial<BodyMember>): BodyMember => ({
  body_membership_id: Math.random().toString(36),
  person_id: null,
  member_name: 'Someone',
  role: 'council_member',
  role_title: 'City Councilor',
  district: null,
  start_date: null,
  end_date: null,
  is_current: true,
  source: 'officials',
  ...over,
})
const body = (over: Partial<GoverningBody>): GoverningBody =>
  ({ governing_body_id: 'g', body_name: 'City Council', body_type: 'council', is_primary: true, meeting_count: 1, member_count: 0, members: [], recent_speakers: [], ...over }) as GoverningBody

const council = body({
  members: [
    m({ person_id: 'p-busby', member_name: 'Lee Busby', district: 'District 4', photo_url: 'https://city.example.gov/busby.png', biography: 'Councilor Busby has served since 2017.' }),
    m({ person_id: 'p-howard', member_name: 'Raevan Howard', district: 'District 2' }),
    m({ person_id: 'p-howard', member_name: 'Raevan Howard', role: 'president_pro_tem', role_title: 'President Pro Tempore', district: 'District 2' }),
    m({ person_id: 'p-tyner', member_name: 'Kip Tyner', is_current: false }),
  ],
})
const finance = body({ governing_body_id: 'g2', body_name: 'Finance Committee', is_primary: false, members: [m({ person_id: 'p-busby', member_name: 'Lee Busby' })] })

describe('member cards (#4398)', () => {
  it('makes one card per current person, with their roles, photo, biography and other bodies', () => {
    const cards = memberCards([council, finance])
    expect(cards.map((c) => c.name)).toEqual(['Lee Busby', 'Raevan Howard'])
    expect(cards[0]!.otherBodies).toEqual(['Finance Committee'])
    expect(cards[0]!.photo_url).toBe('https://city.example.gov/busby.png')
    expect(cards[1]!.line).toBe('City Councilor · President Pro Tempore · District 2')
    expect(cards[1]!.photo_url).toBeNull()
  })

  it('draws the photo, or initials when there is none, and the biography only when held', () => {
    const data = { jurisdiction_id: 'x', jurisdiction_name: 'Testville', bodies: [council, finance] } as unknown as JurisdictionBodies
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <MemberCards data={data} />
      </MemoryRouter>,
    )
    expect(html).toContain('Testville City Council')
    expect(html).toContain('src="https://city.example.gov/busby.png"')
    expect(html).toContain('>RH<')
    expect(html).toContain('Also on Finance Committee')
    expect(html.match(/data-testid="member-bio"/g)).toHaveLength(1)
    expect(html).toContain('href="/person/p-busby"')
    expect(html).not.toContain('Kip Tyner')
  })

  it('makes initials from a name', () => {
    expect(initials('Joseph Eatmon, Sr.')).toBe('JE')
    expect(initials('Walt Maddox')).toBe('WM')
    expect(initials('Mary Ann de la Cruz')).toBe('MC')
  })

  it('shows speaking count with info button only when at least 20 meetings were read (#4677)', () => {
    const withCounts = body({
      members: [
        m({ person_id: 'p-busby', member_name: 'Lee Busby', meetings_read: 73, meetings_spoke: 41 }),
        m({ person_id: 'p-howard', member_name: 'Raevan Howard', meetings_read: 19, meetings_spoke: 10 }),
      ],
    })
    const data = { jurisdiction_id: 'x', jurisdiction_name: 'Testville', bodies: [withCounts] } as unknown as JurisdictionBodies
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <MemberCards data={data} />
      </MemoryRouter>,
    )
    expect(html.match(/data-testid="member-speaking"/g)).toHaveLength(1)
    expect(html).toContain('Spoke in 41 of 73 meetings we&#x27;ve read')
    expect(html).not.toContain('Spoke in 10 of 19')
  })
})
