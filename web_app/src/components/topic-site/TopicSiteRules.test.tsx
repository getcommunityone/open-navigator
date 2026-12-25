import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import type { RuleAreas } from '../../api/rentalRules'
import { TOPIC_SITES } from '../../topicSites/topicSites'
import TopicSiteRules from './TopicSiteRules'

vi.mock('../stance/RulesLayerFrame', () => ({ default: () => <div data-testid="rules-map" /> }))

const READ = {
  available: true,
  places: [
    {
      jurisdiction_id: 'p1', jurisdiction_name: 'Testville', state_code: 'AL',
      areas: [{ place_law_area_id: 'a', area_kind: 'historic_district', area_label: 'Historic districts', rule_type: 'x', rule_label: 'x', rule_text: 'Test rule.', palette_key: 'strict', section_cite: 'Sec. 1', law_url: 'https://example.gov/law', law_effective_on: '2026-01-01', checked_on: '2026-01-02' }],
    },
  ],
} as unknown as RuleAreas

function render(stateCode: string | null, city: string | null, data?: RuleAreas) {
  const client = new QueryClient()
  if (data) client.setQueryData(['rental-rule-areas', stateCode], data)
  const out = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/">
        <TopicSiteRules site={TOPIC_SITES['short-term-rentals']!} sectionId="rules" stateCode={stateCode} city={city} />
      </StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return out
}

it('asks for a state first', () => {
  const out = render(null, null)
  expect(out).toContain('Choose your state')
  expect(out).not.toContain('rules-map')
})
it('gives each rule in words with its section and the law', () => {
  const out = render('AL', 'Testville', READ)
  expect(out).toContain('rules-map')
  expect(out).toContain('Test rule.')
  expect(out).toContain('<a href="https://example.gov/law"')
  expect(out).not.toContain('haven’t read')
})
it('says when the town, or every town in the state, has not been read', () => {
  expect(render('AL', 'Elsewhere', READ)).toContain('We haven’t read Elsewhere’s short-term rental law yet.')
  expect(render('GA', null, { available: true, places: [] } as unknown as RuleAreas)).toContain('We haven’t read a town’s short-term rental law in Georgia yet.')
})
it('says no data is available, not that no law was read, when the rules are not held', () => {
  const out = render('GA', null, { available: false, places: [] } as unknown as RuleAreas)
  expect(out).toContain('No data available.')
  expect(out).not.toContain('haven’t read')
})
