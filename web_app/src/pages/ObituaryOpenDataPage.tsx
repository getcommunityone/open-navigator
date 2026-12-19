// #3244: /obituaries/open-data: the mission, licence terms, API endpoints, feed, rate limit and the privacy rule.
import { Link } from 'react-router-dom'
import { LicenseNote } from './ObituaryDirectoryPage'

const code = 'rounded bg-gray-100 px-1 text-sm'

export function OpenDataView() {
  return (
    <div className="mx-auto max-w-3xl space-y-5 p-4" data-obit-open-data="">
      <h1 className="text-2xl font-bold text-gray-900">Obituaries: open data</h1>
      <section className="space-y-1">
        <h2 className="text-lg font-semibold text-gray-900">Why it is free</h2>
        <p className="text-sm text-gray-800">
          CommunityOne is a nonprofit. We publish death notices so families can be found and remembered, and so anyone can
          reuse them, with no key and no fee.
        </p>
      </section>
      <section className="space-y-1">
        <h2 className="text-lg font-semibold text-gray-900">License terms</h2>
        <ul className="list-disc pl-5 text-sm text-gray-800">
          <li>
            <strong>CC BY 4.0</strong>: copy and share freely; keep the credit line shown with the notice (the{' '}
            <code className={code}>attribution</code> field).{' '}
            <a className="underline" href="https://creativecommons.org/licenses/by/4.0/" rel="noreferrer" target="_blank">
              Terms
            </a>
          </li>
          <li>
            <strong>CC0 1.0</strong>: no rights reserved; no credit needed.{' '}
            <a className="underline" href="https://creativecommons.org/publicdomain/zero/1.0/" rel="noreferrer" target="_blank">
              Terms
            </a>
          </li>
        </ul>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-semibold text-gray-900">API</h2>
        <ul className="space-y-1 text-sm text-gray-800">
          <li>
            <code className={code}>GET /api/v1/public/obituaries</code>: parameters <code className={code}>page</code>,{' '}
            <code className={code}>limit</code> (1 to 100, default 20), <code className={code}>q</code>,{' '}
            <code className={code}>city</code>, <code className={code}>state_code</code> and{' '}
            <code className={code}>since_date</code> (a death date on or after it). Newest first.
          </li>
          <li>
            <code className={code}>GET /api/v1/public/obituaries/{'{id_or_slug}'}</code>: one notice.
          </li>
          <li>
            Feed: <a className="underline" href="/obituaries/feed.xml"><code className={code}>/obituaries/feed.xml</code></a> (RSS 2.0, the latest 50 notices).
          </li>
        </ul>
        <p className="text-sm text-gray-800">
          Every item carries its <code className={code}>license_type</code>, <code className={code}>license_url</code> and{' '}
          <code className={code}>attribution</code>. Browsers on any site may call the API (open CORS).
        </p>
        <p className="text-sm text-gray-800">Rate limit: 100 requests a minute per IP address. Beyond that the API answers 429 with a Retry-After header.</p>
      </section>
      <section className="space-y-1">
        <h2 className="text-lg font-semibold text-gray-900">Living people</h2>
        <p className="text-sm text-gray-800">
          The person who died is named in full. Living people named in a notice are shortened to a first name and an initial,
          children&apos;s and grandchildren&apos;s names are replaced by a count, and home addresses and health details are
          left out. Don&apos;t try to restore them.
        </p>
      </section>
      <LicenseNote />
      <p className="text-sm">
        <Link className="underline" to="/obituaries">
          Back to the obituaries
        </Link>
      </p>
    </div>
  )
}

export default function ObituaryOpenDataPage() {
  return <OpenDataView />
}
