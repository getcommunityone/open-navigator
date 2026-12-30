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

export default function About() {
  const giveHref = useGiveHref()
  // The footer's Our mission link lands on its section (#impact); a client-side navigation doesn't scroll to an anchor by itself.
  const { hash } = useLocation()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'start' })
  }, [hash])
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 text-slate-800">
      <h1 className="text-3xl font-bold text-slate-900">About CommunityOne</h1>

      <p className="mt-6 rounded-lg border border-teal-200 bg-teal-50 px-4 py-3 text-base font-medium text-teal-950">
        {OWNERSHIP_STATEMENT}
      </p>

      <section className="mt-8" aria-labelledby="mission">
        <h2 id="mission" className="text-xl font-semibold text-slate-900">
          Our mission
        </h2>
        <p className="mt-2 leading-relaxed">
          CommunityOne reads public records, local government meetings and nonprofit filings so anyone can follow
          what local governments decide.
        </p>
        <p className="mt-3 leading-relaxed">
          CommunityOne Navigator, our open-source app, shows what local government meetings discussed and decided, and
          the nonprofits working in each community. The code is public under the MIT license.
        </p>
        {/* How much we hold, from the real recording counts; nothing shows when they are unavailable. */}
        <CoverageLine scope={{ stateName: null, city: null }} className="mt-3 text-sm text-slate-600" />
      </section>

      {/* Moved from the home page (#4138). */}
      <section id="impact" className="mt-8 scroll-mt-32" aria-labelledby="impact-h">
        <h2 id="impact-h" className="text-xl font-semibold text-slate-900">
          What we aim to do
        </h2>
        <p className="mt-2 leading-relaxed">
          Every person deserves to find the help they need and have a voice in the decisions that shape their lives. But
          public resources are scattered, gaps go unseen, and communities are left navigating alone.
        </p>
        <p className="mt-3 leading-relaxed">
          CommunityOne connects residents, leaders and funders to what local governments are doing, from the public
          record.
        </p>
        <p className="mt-3">
          <a
            href="/pdf/c1_strategic_plan.pdf"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline underline-offset-4"
          >
            Read our strategic plan (PDF)
          </a>
        </p>
      </section>

      <section className="mt-8" aria-labelledby="contact">
        <h2 id="contact" className="text-xl font-semibold text-slate-900">
          Contact
        </h2>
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

      <GetInvolved />

      <SponsorsSection />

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
