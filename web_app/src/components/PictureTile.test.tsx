import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import PictureTile from './PictureTile'

const tile = (on: boolean) => renderToStaticMarkup(<PictureTile picture="housing" name="Housing" detail="12 meetings" on={on} onClick={() => {}} />)

describe('PictureTile', () => {
  it('is a button named by its words, with a drawing that stays silent', () => {
    expect(tile(false)).toContain('aria-pressed="false"')
    expect(tile(false)).toContain('src="/story-photos/housing.webp"')
    expect(tile(false)).toContain('alt=""')
    expect(tile(false)).toContain('12 meetings')
    expect(tile(true)).toContain('aria-pressed="true"')
  })
})
