/**
 * The release the site was built from, for the footer (#3594, web_docs/docs/development/release-process.md).
 *
 * The deploy bakes the git tag into the build as VITE_APP_VERSION. Only a real release tag (`v1.0.0`) or a release
 * candidate (`v1.0.0-rc.1`) is shown, linked to its GitHub Release. A local run, an untagged build
 * (`v1.0.0-12-gabc1234`) or no value shows nothing: no made-up number.
 */

export const RELEASE_TAG = /^v\d+\.\d+\.\d+(-rc\.\d+)?$/

export const RELEASES_URL = 'https://github.com/getcommunityone/open-navigator/releases/tag/'

export type ReleaseLink = { label: string; href: string }

export function releaseLink(version: string | undefined | null): ReleaseLink | null {
  const v = (version ?? '').trim()
  if (!RELEASE_TAG.test(v)) return null
  return { label: v, href: `${RELEASES_URL}${v}` }
}
