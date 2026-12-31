import { describe, expect, it } from 'vitest'
import { vimeoEmbedUrl } from './vimeoEmbed'

describe('vimeoEmbedUrl (#5915)', () => {
  it('plays a public video, from a second when asked', () => {
    expect(vimeoEmbedUrl('https://vimeo.com/1251798739')).toBe('https://player.vimeo.com/video/1251798739?dnt=1')
    expect(vimeoEmbedUrl('https://vimeo.com/1251798739', 754.6)).toBe('https://player.vimeo.com/video/1251798739?dnt=1#t=754s')
  })
  it('keeps the key of an unlisted video', () => {
    expect(vimeoEmbedUrl('https://vimeo.com/123/abc123')).toBe('https://player.vimeo.com/video/123?dnt=1&h=abc123')
    expect(vimeoEmbedUrl('https://player.vimeo.com/video/123?h=abc123')).toBe('https://player.vimeo.com/video/123?dnt=1&h=abc123')
  })
  it('refuses anything that is not one Vimeo video', () => {
    for (const url of [null, '', 'https://vimeo.com/user100351763', 'https://vimeo.com.example.org/1', 'javascript:alert(1)', 'https://example.org/1'])
      expect(vimeoEmbedUrl(url)).toBeNull()
  })
})
