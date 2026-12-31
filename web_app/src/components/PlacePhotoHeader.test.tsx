import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchPlacePhoto, type PlacePhoto } from '../api/placePhoto'
import PlacePhotoHeader from './PlacePhotoHeader'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

// #2327: a synthetic Commons file, used only in this test.
const photo: PlacePhoto = {
  place_photo_id: 'pp_1',
  jurisdiction_id: 'tuscaloosa_0177256',
  image_url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Example.jpg/1600px-Example.jpg',
  credit_author: 'Example Author',
  license: 'CC BY-SA 4.0',
  license_url: 'https://creativecommons.org/licenses/by-sa/4.0',
  commons_page_url: 'https://commons.wikimedia.org/wiki/File:Example.jpg',
  source_property: 'P948',
}

describe('PlacePhotoHeader', () => {
  it('shows the photo with a credit naming the author, licence and Wikimedia Commons, linked to the file page', () => {
    const h = renderToStaticMarkup(
      <PlacePhotoHeader placeName="Tuscaloosa" photo={photo}>
        <h1>Tuscaloosa</h1>
      </PlacePhotoHeader>,
    )
    expect(h).toContain('data-testid="place-header-photo"')
    expect(h).toContain(`src="${photo.image_url}"`)
    expect(h).toContain('alt="Tuscaloosa, photo by Example Author"')
    expect(h).toContain(`href="${photo.commons_page_url}"`)
    expect(h).toContain('>Example Author</a>')
    expect(h).toContain(`href="${photo.license_url}"`)
    expect(h).toContain('>CC BY-SA 4.0</a>')
    expect(h).toContain('via Wikimedia Commons')
    expect(h).toContain('<h1>Tuscaloosa</h1>')
  })

  it('names the licence as text when there is no licence link', () => {
    const h = renderToStaticMarkup(<PlacePhotoHeader placeName="Tuscaloosa" photo={{ ...photo, license_url: null }} />)
    expect(h).toContain(', CC BY-SA 4.0, via Wikimedia Commons')
    expect(h).not.toContain('creativecommons.org')
  })

  it('has a plain background and no image or credit when there is no photo', () => {
    const h = renderToStaticMarkup(
      <PlacePhotoHeader placeName="Tuscaloosa" photo={null}>
        <h1>Tuscaloosa</h1>
      </PlacePhotoHeader>,
    )
    expect(h).toContain('data-testid="place-header-plain"')
    expect(h).not.toContain('<img')
    expect(h).not.toContain('Wikimedia')
    expect(h).toContain('<h1>Tuscaloosa</h1>')
  })
})

describe('the banner (#4326)', () => {
  const css = readFileSync(new URL('./PlacePhotoHeader.css', import.meta.url), 'utf8')

  it('keeps the photo height while the photo is looked up, and draws nothing in its place', () => {
    const h = renderToStaticMarkup(<PlacePhotoHeader placeName="Testville" photo={undefined} />)
    expect(h).toContain('class="place-banner"')
    expect(h).not.toContain('<img')
    expect(h).not.toContain('Wikimedia')
  })

  it('has no spotlight that follows the pointer (#4393)', () => {
    expect(css).not.toContain('var(--mx')
    expect(renderToStaticMarkup(<PlacePhotoHeader placeName="Testville" photo={undefined} />)).not.toContain('--mx')
  })

  it('lets clicks through the scrim and stops all three animations for reduced motion', () => {
    expect(css).toMatch(/\.place-banner__scrim \{[^}]*pointer-events: none/)
    const still = css.slice(css.indexOf('(prefers-reduced-motion: reduce)'))
    for (const part of ['__scrim', '__text', '__eyebrow::before']) expect(still).toContain(`.place-banner${part}`)
    expect(still).toContain('animation: none')
  })

  it('answers the pointer the way a story card does (#4384)', () => {
    const card = readFileSync(new URL('./place/StoryCard.css', import.meta.url), 'utf8')
    expect(css).toMatch(/\.place-banner:hover \.place-banner__photo \{ transform: scale\(1\.03\)/)
    expect(card).toMatch(/\.story-card--linked:hover \.story-card__picture \{ transform: scale\(1\.03\)/)
    expect(css).toMatch(/\.place-banner:hover \.place-banner__scrim \{ opacity: 0\.45/)
    expect(card).toMatch(/\.story-card--linked:hover \.story-card__scrim \{ opacity: 0\.45/)
  })

  it('keeps the desktop banner height (#4792), and a shorter photo on phones so the first story is on the first screen (#5542, #5790)', () => {
    expect(css).toMatch(/@media \(min-width: 768px\) \{\s*\.place-banner:not\(\.place-banner--plain\) \{ min-height: clamp\(220px, 19vw, 240px\); \}\s*\}/)
    expect(css).toMatch(/@media \(max-width: 680px\) \{\s*(?:\/\*[^*]*\*\/\s*)?\.place-banner \{ min-height: 120px; \}/)
    expect(css).toMatch(/\.place-banner--plain \{ min-height: 200px; \}/)
  })
})

describe('fetchPlacePhoto', () => {
  beforeEach(() => vi.mocked(api.get).mockReset())

  it('calls the photo route with the id encoded', async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { jurisdiction_id: 'a b', available: false, photo: null } } as never)
    const body = await fetchPlacePhoto('a b')
    expect(api.get).toHaveBeenCalledWith('/jurisdiction/a%20b/photo')
    expect(body.available).toBe(false)
    expect(body.photo).toBeNull()
  })
})
