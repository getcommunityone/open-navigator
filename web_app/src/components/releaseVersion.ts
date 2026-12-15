/**
 * The release the site was built from, for the footer (#3594, #3597, web_docs/docs/development/release-process.md).
 *
 * The deploy bakes the git tag into the build as VITE_APP_VERSION. Only a real release tag (`v1.0.0`) or a release
 * candidate (`v1.0.0-rc.1`) is shown. A release links to its GitHub Release. A release candidate links to the release
 * process page: its GitHub pre-release is published only sometimes, so a link to it could be a 404. A local run, an
 * untagged build (`v1.0.0-12-gabc1234`) or no value shows nothing: no made-up number.
 */
import { docsUrl } from '../utils/docsLinks'

export const RELEASE_TAG = /^v\d+\.\d+\.\d+(-rc\.\d+)?$/

export const RELEASES_URL = 'https://github.com/getcommunityone/open-navigator/releases/tag/'

export const RELEASE_PROCESS_URL = docsUrl('/development/release-process')

export type ReleaseLink = { label: string; href: string; title: string }

export function releaseLink(version: string | undefined | null): ReleaseLink | null {
  const v = (version ?? '').trim()
  if (!RELEASE_TAG.test(v)) return null
  if (v.includes('-rc.')) {
    return { label: v, href: RELEASE_PROCESS_URL, title: 'A release candidate: how releases work' }
  }
  return { label: v, href: `${RELEASES_URL}${v}`, title: 'What changed in this release' }
}
