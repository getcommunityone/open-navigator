import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { EMERGENCY_NOTICE } from '../../api/careLinks'
import { TOPIC_SITES } from '../../topicSites/topicSites'
import { TopicSiteCareBefore, TopicSiteCareNear, TopicSiteCarePaying } from './TopicSiteCare'

const site = TOPIC_SITES['access-to-health-care']!
const text = (n: ReactNode) => {
  const client = new QueryClient()
  const html = renderToStaticMarkup(<QueryClientProvider client={client}><StaticRouter location="/">{n}</StaticRouter></QueryClientProvider>)
  client.clear()
  return html.split('&#x27;').join("'")
}
const PAGES: [string, ReactNode][] = [
  ['Other ways to get care', <TopicSiteCareNear />],
  ['Paying for care', <TopicSiteCarePaying site={site} sectionId="paying" stateCode="AL" />],
  ['Before you go', <TopicSiteCareBefore stateCode="AL" city="Testville" />],
  ['Before you go, no town yet', <TopicSiteCareBefore stateCode={null} city={null} />],
]

describe('the care pages', () => {
  it.each(PAGES)('%s says to call 911 in an emergency, once', (_name, page) => {
    expect(text(page).split(EMERGENCY_NOTICE)).toHaveLength(2)
  })
  it('say how a ZIP code is used, before one is typed', () => {
    expect(text(<TopicSiteCareNear />)).toContain("We don't keep your ZIP code.")
  })
  it('keep the state when moving from paying to finding a clinic', () => {
    expect(text(<TopicSiteCarePaying site={site} sectionId="paying" stateCode="AL" />)).toContain('/stories/access-to-health-care/alabama?section=care')
  })
})
