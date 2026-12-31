import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import routesData from '../data/seo/routes.json'
import { docsUrl } from '../utils/docsLinks'
import { CONTACT_EMAIL, contactMailto } from '../utils/contact'
import GetInvolved from '../components/GetInvolved'
import SponsorsSection from '../components/SponsorsSection'
import CoverageLine from '../components/stance/CoverageLine'
import { PAYPAL_DONATE_URL } from '../components/actions/DollarAsk'
import { DONATE_PAYPAL_LINE } from '../components/GetInvolved'
import { useGiveHref } from '../hooks/useGiveHref'
import { NEUTRAL_LINE } from '../utils/neutralLine'

// #1605: the public page Google asks for, naming who owns and operates communityone.com. Every fact here is one
// the site already publishes (the Organization JSON-LD in index.html, utils/contact.ts, routes.json sameAs);
// nothing is added that the organization hasn't stated (CLAUDE.md "No Fabricated Data").

export const OWNERSHIP_STATEMENT =
  'CommunityOne Navigator (operating as CommunityOne) is a 501(c)(3) nonprofit organization and the official owner and operator of communityone.com.'

const SOCIAL_LABELS: Record<string, string> = {
  'linkedin.com': 'LinkedIn',
  'facebook.com': 'Facebook',
  'instagram.com': 'Instagram',
  'x.com': 'X',
  'youtube.com': 'YouTube',
  'github.com': 'GitHub',
}

function socialLabel(url: string): string {
  const host = new URL(url).hostname.replace(/^www\./, '')
  return SOCIAL_LABELS[host] ?? host
}

/** Three short facts under the mission, in the prototypes' order (#5845). Each is something the site does today. */
const FACTS = [
  { kicker: 'Public records', title: 'Check it yourself', body: 'Decisions and quotes link back to the meeting they came from.' },
  { kicker: 'Nonpartisan', title: 'No positions, no endorsements', body: 'We show what was said for and against, and take no side.' },
  { kicker: 'Nonprofit', title: 'Free for residents', body: 'Read and search without an account. We are a 501(c)(3) in Tuscaloosa, Alabama.' },
] as const

const CARD = 'rounded-2xl border border-stone-200 bg-white'

/** `/about`: our mission first (#5845, owner 2026-12-30), in the layout the design prototypes share, then who we are. */
export default function About() {
  const giveHref = useGiveHref()
  // Old links end in #mission or #impact; a client-side navigation doesn't scroll to an anchor by itself.
  const { hash } = useLocation()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'start' })
  }, [hash])
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 text-slate-800">
      <header id="impact" className="scroll-mt-32 text-center">
        <p className="m-0 inline-block rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-bold uppercase tracking-wide text-teal-800">
          501(c)(3) nonprofit · Nonpartisan
        </p>
        <h1 id="mission" className="mt-4 scroll-mt-32 text-4xl font-bold text-slate-900 sm:text-5xl">Our mission</h1>
        <p className="mx-auto mt-3 max-w-2xl text-lg text-slate-700">
          Connecting residents, leaders and funders to what local governments are doing.
        </p>
        <p className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Link to="/" className="inline-flex min-h-[44px] items-center rounded-xl bg-teal-700 px-6 font-bold text-white no-underline hover:bg-teal-800">
            Start exploring
          </Link>
          <a
            href="/pdf/c1_strategic_plan.pdf"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-[44px] items-center rounded-xl border border-teal-700 bg-white px-6 font-bold text-teal-800 no-underline hover:bg-teal-50"
          >
            Our strategic plan (PDF)
          </a>
        </p>
      </header>

      <section className={`${CARD} mt-8 p-6 sm:p-9`} aria-labelledby="one-map">
        <h2 id="one-map" className="text-2xl font-bold text-slate-900">
          One map for every community
        </h2>
        <p className="mt-3 text-lg leading-relaxed">
          Every person deserves to find the help they need and have a voice in the decisions that shape their lives. But
          public resources are scattered, gaps go unseen, and communities are left navigating alone.
        </p>
        <p className="mt-3 text-lg leading-relaxed">
          CommunityOne aims to change that. We read public records, local government meetings and nonprofit filings, so
          anyone can follow what is decided where they live.
        </p>
        {/* How much we hold, from the real recording counts; nothing shows when they are unavailable. */}
        <CoverageLine scope={{ stateName: null, city: null }} className="mt-4 text-sm text-slate-600" />
      </section>

      <ul className="mt-6 grid gap-4 sm:grid-cols-3" data-testid="mission-facts">
        {FACTS.map((f) => (
          <li key={f.kicker} className={`${CARD} p-5`}>
            <p className="m-0 text-xs font-bold uppercase tracking-wide text-teal-800">{f.kicker}</p>
            <h2 className="mt-2 text-lg font-bold text-slate-900">{f.title}</h2>
            <p className="mt-1 text-sm text-slate-700">{f.body}</p>
          </li>
        ))}
      </ul>

      <p className="mx-auto mt-6 max-w-2xl text-center text-sm text-slate-600">{NEUTRAL_LINE}</p>

      <GetInvolved />

      <SponsorsSection />

      <section className="mt-8" aria-labelledby="contact">
        <h2 id="contact" className="text-xl font-semibold text-slate-900">
          Contact
        </h2>
        <p className="mt-2">{OWNERSHIP_STATEMENT}</p>
        <dl className="mt-3 space-y-3">
          <div>
            <dt className="text-sm font-semibold text-slate-500">Organization</dt>
            <dd>CommunityOne Navigator (operating as CommunityOne)</dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-slate-500">Tax-exempt status</dt>
            <dd>
              501(c)(3) nonprofit ·{' '}
              {/* Same public record the site footer links (#1084), so anyone can verify the charity. */}
              <a
                href="https://projects.propublica.org/nonprofits/organizations/422467803"
                target="_blank"
                rel="noopener noreferrer"
                className="text-teal-700 underline underline-offset-2"
              >
                EIN 42-2467803
              </a>
            </dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-slate-500">Location</dt>
            <dd>Tuscaloosa, Alabama</dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-slate-500">Website</dt>
            <dd>
              <a href="https://www.communityone.com/" className="text-teal-700 underline underline-offset-2">
                communityone.com
              </a>
            </dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-slate-500">Email</dt>
            <dd>
              <a href={contactMailto('About CommunityOne')} className="text-teal-700 underline underline-offset-2">
                {CONTACT_EMAIL}
              </a>
            </dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-slate-500">Message us</dt>
            <dd>
              <Link to="/chat" className="text-teal-700 underline underline-offset-2">
                Chat &amp; contact
              </Link>
            </dd>
          </div>
          <div>
            <dt className="text-sm font-semibold text-slate-500">Official accounts</dt>
            <dd className="flex flex-wrap gap-x-4 gap-y-1">
              {routesData.sameAs.map((url) => (
                <a
                  key={url}
                  href={url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-teal-700 underline underline-offset-2"
                >
                  {socialLabel(url)}
                </a>
              ))}
            </dd>
          </div>
        </dl>
      </section>

      {/* Owner, 2026-12-29: Donate is at the bottom of this page, not in the header (#5628). */}
      <section className="mt-8 text-center" aria-label="Donate">
        <a
          href={giveHref}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="about-donate-link"
          className="inline-flex min-h-[44px] items-center rounded-xl bg-[#354F52] px-8 text-base font-bold text-white hover:shadow-lg"
        >
          Donate ↗
        </a>
        {giveHref === PAYPAL_DONATE_URL && <p className="mt-2 text-sm text-gray-600">{DONATE_PAYPAL_LINE}</p>}
      </section>

      <section className="mt-8 text-sm text-slate-600" aria-label="Policies">
        <a href={docsUrl('/legal/privacy-policy')} className="underline underline-offset-2">
          Privacy Policy
        </a>
        {' · '}
        <a href={docsUrl('/legal/terms-of-service')} className="underline underline-offset-2">
          Terms of Service
        </a>
        {' · '}
        <a href={docsUrl('/legal/data-deletion')} className="underline underline-offset-2">
          Data deletion
        </a>
      </section>
    </div>
  )
}
