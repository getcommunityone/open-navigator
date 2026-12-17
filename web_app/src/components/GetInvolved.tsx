import { HeartIcon, LightBulbIcon, UserGroupIcon } from '@heroicons/react/24/outline'
import { useSavedState } from '../contexts/LocationContext'
import { contactMailto } from '../utils/contact'
import { mayAsk } from '../utils/givingStates'

/** CommunityOne's volunteer project on DemocracyLab (#2069). */
export const DEMOCRACYLAB_PROJECT_URL = 'https://www.democracylab.org/projects/1951'

/** The three ways to help, in display order (#2069). Every link is real: no placeholders. */
export const GET_INVOLVED = [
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
    body: 'Help build CommunityOne Navigator. Our volunteer project, with its open roles, is on DemocracyLab.',
    cta: 'Volunteer on DemocracyLab',
    href: DEMOCRACYLAB_PROJECT_URL,
    external: true,
    Icon: UserGroupIcon,
  },
  {
    key: 'donate',
    title: 'Donate',
    body:
      'CommunityOne Navigator is a 501(c)(3) nonprofit (EIN 42-2467803), so donations are tax-deductible to the ' +
      'extent the law allows. To give, email us and put "Donation" in the subject.',
    cta: 'Email about a donation',
    href: contactMailto('Donation'),
    external: false,
    Icon: HeartIcon,
  },
] as const

/**
 * Get involved (#2069): share an idea, volunteer or donate. It was on the old Support page and moved to About when
 * `/support` began opening Chat and contact (#4211).
 */
export default function GetInvolved() {
  const state = useSavedState()
  return <GetInvolvedView canAsk={mayAsk(state, state)} />
}

/** The cards. Donate is left out unless the reader's saved town is in a state where we may ask for a gift (#4339). */
export function GetInvolvedView({ canAsk }: { canAsk: boolean }) {
  const cards = GET_INVOLVED.filter((c) => c.key !== 'donate' || canAsk)
  return (
    <section id="get-involved" className="mt-8" aria-labelledby="get-involved-heading">
      <h2 id="get-involved-heading" className="mb-4 text-2xl font-bold" style={{ color: '#354F52' }}>
        Get involved
      </h2>
      <ul className={`grid gap-6 ${canAsk ? 'md:grid-cols-3' : 'md:grid-cols-2'}`}>
        {cards.map(({ key, title, body, cta, href, external, Icon }) => (
          <li key={key} className="bg-white rounded-xl shadow p-6 flex flex-col">
            <Icon className="h-8 w-8 mb-3" style={{ color: '#354F52' }} aria-hidden="true" />
            <h3 className="text-lg font-semibold mb-2" style={{ color: '#354F52' }}>
              {title}
            </h3>
            <p className="text-gray-600 text-sm mb-4 flex-1">{body}</p>
            <a
              href={href}
              {...(external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
              className="inline-flex items-center justify-center px-4 py-2 rounded-lg text-white text-sm font-semibold transition-all hover:shadow-lg"
              style={{ backgroundColor: '#354F52' }}
            >
              {cta}
            </a>
          </li>
        ))}
      </ul>
    </section>
  )
}
