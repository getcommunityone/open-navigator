import { HeartIcon, LightBulbIcon, UserGroupIcon } from '@heroicons/react/24/outline'
import { useSavedState } from '../contexts/LocationContext'
import { contactMailto } from '../utils/contact'
import { docsUrl } from '../utils/docsLinks'
import { mayAsk } from '../utils/givingStates'
import { PAYPAL_DONATE_URL, ZEFFY_FORM_URL } from './actions/DollarAsk'

/** CommunityOne's volunteer project on DemocracyLab (#2069). */
export const DEMOCRACYLAB_PROJECT_URL = 'https://www.democracylab.org/projects/1951'

/** How volunteering works, on the docs site: read it before applying on DemocracyLab. */
export const VOLUNTEER_DOCS_URL = docsUrl('/volunteers')

/** What the Donate card says where we don't ask for a gift ourselves (#4339): who takes it, as with the footer's Donate link
 *  (owner, 2026-12-29, #5572). */
export const DONATE_PAYPAL_LINE = 'PayPal Giving Fund, a separate charity, takes gifts for CommunityOne and passes them on to us.'

type Card = {
  key: string
  title: string
  body: string
  cta: string
  href: string
  external: boolean
  Icon: typeof HeartIcon
  /** An optional second link, under the button. */
  more?: { label: string; href: string; external?: boolean }
}

/** The three ways to help, in display order (#2069). Every link is real: no placeholders. */
export const GET_INVOLVED: readonly Card[] = [
  {
    key: 'idea',
    title: 'Share an idea',
    body: 'Have an idea for a feature, or a place we should cover? Email us and put "Idea" in the subject.',
    cta: 'Email an idea',
    href: contactMailto('Idea'),
    external: false,
    Icon: LightBulbIcon,
  },
  {
    key: 'volunteer',
    title: 'Volunteer',
    body:
      'Help build CommunityOne Navigator. Read how volunteering works, then apply on DemocracyLab, where our open roles ' +
      'are listed.',
    cta: 'Apply to help ↗',
    href: DEMOCRACYLAB_PROJECT_URL,
    external: true,
    Icon: UserGroupIcon,
    more: { label: 'How volunteering works', href: VOLUNTEER_DOCS_URL },
  },
  {
    key: 'donate',
    title: 'Donate',
    body:
      'CommunityOne Navigator is a 501(c)(3) nonprofit (EIN 42-2467803), so donations are tax-deductible to the ' +
      'extent the law allows. Give by card on our own form, or with PayPal.',
    cta: 'Donate by card ↗',
    href: ZEFFY_FORM_URL,
    external: true,
    Icon: HeartIcon,
    more: { label: 'Donate with PayPal ↗', href: PAYPAL_DONATE_URL, external: true },
  },
]

/** The Donate card outside `ASK_STATES`, and with no town known: PayPal only. */
const DONATE_PAYPAL: Card = {
  key: 'donate',
  title: 'Donate',
  body: DONATE_PAYPAL_LINE,
  cta: 'Donate with PayPal ↗',
  href: PAYPAL_DONATE_URL,
  external: true,
  Icon: HeartIcon,
}

/**
 * Get involved (#2069): share an idea, volunteer or donate. It was on the old Support page and moved to About when
 * `/support` began opening Chat and contact (#4211).
 */
export default function GetInvolved() {
  const state = useSavedState()
  return <GetInvolvedView canAsk={mayAsk(state, state)} />
}

/** The cards. Donate offers our own form and PayPal when the reader's saved town is in a state where we may ask for a gift
 *  (#4339), and PayPal alone everywhere else (#5572). */
export function GetInvolvedView({ canAsk }: { canAsk: boolean }) {
  const cards = GET_INVOLVED.map((c) => (c.key === 'donate' && !canAsk ? DONATE_PAYPAL : c))
  return (
    <section id="get-involved" className="mt-8" aria-labelledby="get-involved-heading">
      <h2 id="get-involved-heading" className="mb-4 text-2xl font-bold" style={{ color: '#354F52' }}>
        Get involved
      </h2>
      <ul className="grid gap-6 md:grid-cols-3">
        {cards.map(({ key, title, body, cta, href, external, Icon, more }) => (
          <li key={key} className="bg-white rounded-xl shadow p-6 flex flex-col">
            <Icon className="h-8 w-8 mb-3" style={{ color: '#354F52' }} aria-hidden="true" />
            <h3 className="text-lg font-semibold mb-2" style={{ color: '#354F52' }}>
              {title}
            </h3>
            <p className="text-gray-600 text-sm mb-4 flex-1">
              {/* The EIN and "tax-deductible" stay whole at the end of a line. */}
              {body.split(/(EIN 42-2467803|tax-deductible)/).map((part, i) => (i % 2 ? <span key={i} className="whitespace-nowrap">{part}</span> : part))}
            </p>
            <a
              href={href}
              {...(external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
              className="flex min-h-[44px] items-center justify-center whitespace-nowrap rounded-lg px-4 text-center text-sm font-semibold text-white transition-all hover:shadow-lg"
              style={{ backgroundColor: '#354F52' }}
            >
              {cta}
            </a>
            {/* Every card keeps this row, with or without a second link, so the buttons share one line. */}
            <p className="m-0 mt-1 flex min-h-[44px] items-center justify-center text-center text-sm max-md:empty:hidden">
              {more && (
                <a href={more.href} {...(more.external ? { target: '_blank', rel: 'noopener noreferrer' } : {})} className="font-semibold underline" style={{ color: '#354F52' }}>
                  {more.label}
                </a>
              )}
            </p>
          </li>
        ))}
      </ul>
    </section>
  )
}
