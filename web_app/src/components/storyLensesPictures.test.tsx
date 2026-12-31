import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { LensCarousel, toRenderCards, withPictures, type ApiCard } from './StoryLenses'

const card = (headline: string, video_id: string | null = null): ApiCard => ({ headline, video_id, stats: [], jurisdiction: 'Testville', url: '/x' }) as ApiCard
const row = (cards: ApiCard[]) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter><LensCarousel cards={cards} lens={{ id: 'whats-new', em: '', label: 'Latest meetings', clr: '#2563eb' }} /></MemoryRouter>
    </QueryClientProvider>,
  )

describe('a row card with no recording has a picture (#5824)', () => {
  it('picks it from the title and never repeats one in the row', () => {
    const got = withPictures(toRenderCards([card('Park Board Meeting'), card('City Council'), card('City Council'), card('City Council')], false)).map((c) => c.picture)
    expect(got[0]).toBe('parks')
    expect(got[1]).toBe('public-meeting')
    expect(new Set(got).size).toBe(4)
  })
  it('leaves a card with a recording its own still', () => {
    expect(withPictures(toRenderCards([card('City Council', 'fyiAyrjPpuE')], false))[0]!.picture).toBeUndefined()
  })
  it('draws the picture and says once that it is an illustration', () => {
    const html = row([card('City Council', 'fyiAyrjPpuE'), card('City Council'), card('Park Board')])
    expect(html.match(/data-story-picture=/g)).toHaveLength(2)
    expect(html.match(/data-testid="picture-note"/g)).toHaveLength(1)
    expect(html).toContain('AI illustration')
  })
  it('has no such line when every card has a recording', () => {
    expect(row([card('City Council', 'fyiAyrjPpuE')])).not.toContain('picture-note')
  })
})
