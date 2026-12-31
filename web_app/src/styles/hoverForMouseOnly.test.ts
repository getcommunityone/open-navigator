// A phone keeps the "mouse over" look after a tap, so the site's hover styles are for a mouse only (#5863).
import { describe, expect, it } from 'vitest'
import postcss from 'postcss'
import tailwind, { type Config } from 'tailwindcss'
// @ts-expect-error a plain JavaScript file with no types of its own
import settings from '../../tailwind.config.js'

const config = settings as Config

describe('hover styles', () => {
  it('are only for a device with a real pointer', async () => {
    const { css } = await postcss([tailwind({ ...config, content: [{ raw: '<a class="hover:underline"></a>' }] })]).process('@tailwind utilities', { from: undefined })
    expect(css).toMatch(/@media \(hover: hover\) and \(pointer: fine\) \{\s*\.hover\\:underline:hover/)
  })
})
