import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import LocalGroupsPanel, { LOCAL_GROUPS_SIDE_NOTE } from './LocalGroupsPanel'

vi.mock('../../hooks/useTopicLocalGroups', () => ({
  useTopicLocalGroups: () => ({
    isLoading: false,
    isError: false,
    data: {
      topic_slug: 'license-plate-readers',
      available: true,
      scope: 'national',
      state_code: null,
      state: null,
      city: null,
      total: 1,
      groups: [{
        group_id: 'g1',
        name: 'Example Group A',
        area: 'Exampleville',
        state_code: 'AL',
        state: 'Alabama',
        country: 'US',
        website_url: 'https://example.org/group-a',
        link_kind: 'website',
        description: 'We meet monthly to talk about plate readers.',
      }],
      source_name: 'DeFlock',
      source_url: 'https://deflock.org/groups',
      note: 'These groups are independently run and are not affiliated with DeFlock.',
      last_updated: null,
    },
  }),
}))

describe('local groups say the list is one side (#4313)', () => {
  it('says the list is against the cameras only, that none in favor are on record, and shows the neutral line', () => {
    const html = renderToStaticMarkup(
      <LocalGroupsPanel topic="license-plate-readers" />,
    )
    expect(html).toContain(LOCAL_GROUPS_SIDE_NOTE)
    expect(html).toContain('groups against the cameras only')
    expect(html).toContain('no list of groups in favor')
    expect(html).toContain(NEUTRAL_LINE)
  })

  it('shows the group\'s own site description, labelled as theirs (#2237)', () => {
    const html = renderToStaticMarkup(<LocalGroupsPanel topic="license-plate-readers" />)
    expect(html).toContain('From the group’s own site')
    expect(html).toContain('We meet monthly to talk about plate readers.')
  })
})
