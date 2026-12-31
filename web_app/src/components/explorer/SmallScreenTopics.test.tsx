import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import MeetingTopicsGroup from './MeetingTopicsGroup'
import SmallScreenTopics from './SmallScreenTopics'

describe('SmallScreenTopics', () => {
  it('offers every topic and its places below xl', () => {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <SmallScreenTopics>
          <MeetingTopicsGroup topic="license-plate-readers" question={null} onPick={() => {}} places={null} onPickPlaces={() => {}} />
        </SmallScreenTopics>
      </QueryClientProvider>,
    )
    expect(html).toContain('xl:hidden')
    expect(html).toContain('Data centers')
    expect(html).toContain('Choose a topic')
    expect(html).toContain('Camera locations')
  })
  it('names the topic on the map', () => {
    const html = renderToStaticMarkup(<SmallScreenTopics current="Data centers">list</SmallScreenTopics>)
    expect(html.replace(/<[^>]*>/g, '')).toContain('Choose a topic. On the map: Data centersChange')
  })
})
