import { describe, expect, it } from 'vitest'
import { releaseLink } from './releaseVersion'

describe('releaseLink (#3594)', () => {
  it('links a release tag to its GitHub Release', () => {
    expect(releaseLink('v1.0.0')).toEqual({
      label: 'v1.0.0',
      href: 'https://github.com/getcommunityone/open-navigator/releases/tag/v1.0.0',
    })
  })

  it('links a release candidate', () => {
    expect(releaseLink('v1.0.0-rc.2')?.label).toBe('v1.0.0-rc.2')
  })

  it.each([undefined, null, '', 'dev', '0.0.0', '1.0.0', 'v1.0.0-12-gabc1234', 'abc1234', 'v1.0', 'v1.0.0-beta.1'])(
    'shows nothing for %s',
    (v) => {
      expect(releaseLink(v)).toBeNull()
    },
  )
})
