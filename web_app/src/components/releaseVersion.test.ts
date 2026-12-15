import { describe, expect, it } from 'vitest'
import { RELEASE_PROCESS_URL, releaseLink } from './releaseVersion'

describe('releaseLink (#3594)', () => {
  it('links a release tag to its GitHub Release', () => {
    expect(releaseLink('v1.0.0')).toEqual({
      label: 'v1.0.0',
      href: 'https://github.com/getcommunityone/open-navigator/releases/tag/v1.0.0',
      title: 'What changed in this release',
    })
  })

  it('links a release candidate to the release process page, not a pre-release that may not exist (#3597)', () => {
    const link = releaseLink('v1.0.0-rc.2')
    expect(link?.label).toBe('v1.0.0-rc.2')
    expect(link?.href).toBe(RELEASE_PROCESS_URL)
    expect(link?.href).toMatch(/\/docs\/development\/release-process$/)
    expect(link?.href).not.toContain('/releases/tag/')
  })

  it.each([undefined, null, '', 'dev', '0.0.0', '1.0.0', 'v1.0.0-12-gabc1234', 'abc1234', 'v1.0', 'v1.0.0-beta.1'])(
    'shows nothing for %s',
    (v) => {
      expect(releaseLink(v)).toBeNull()
    },
  )
})
