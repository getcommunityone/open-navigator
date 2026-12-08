import { EnvelopeIcon, HeartIcon, LightBulbIcon, UserGroupIcon } from '@heroicons/react/24/outline'
import { contactMailto } from '../utils/contact'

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
 * Contact page — the simple "Get in Touch" card, plus "Get involved" (#2069).
 *
 * Mirrors the legacy home-page contact CTA (a single mailto button) rather than
 * the previous full ticket form. "Chat & Contact" in the profile menu and footer opens the chat, which
 * carries the same contact link at its top (#860 / #952); this page stays for existing links.
 */
export default function Support() {
  return (
    <section
      id="contact"
      className="py-20 px-4 bg-gradient-to-br from-gray-50 to-blue-50"
    >
      <div className="max-w-4xl mx-auto">
        <div className="bg-white rounded-2xl shadow-xl p-12 text-center">
          <EnvelopeIcon className="h-16 w-16 mx-auto mb-6" style={{ color: '#354F52' }} />
          <h2 className="text-4xl md:text-5xl font-bold mb-4" style={{ color: '#354F52' }}>
            Get in Touch
          </h2>
          <p className="text-xl text-gray-600 mb-8">
            Questions, feedback, or ideas? We'd love to hear from you.
            Report bugs, request features, or ask questions about jurisdiction coverage.
          </p>
          <div className="flex justify-center">
            <a
              href={contactMailto()}
              className="inline-flex items-center justify-center px-8 py-4 rounded-lg text-white font-semibold transition-all hover:shadow-lg"
              style={{ backgroundColor: '#354F52' }}
            >
              <EnvelopeIcon className="h-5 w-5 mr-2" />
              Email Us
            </a>
          </div>
          <p className="text-sm text-gray-500 mt-6">
            Your feedback helps us improve the platform for everyone.
          </p>
        </div>

        <div id="get-involved" className="mt-12">
          <h2 className="text-3xl font-bold mb-6 text-center" style={{ color: '#354F52' }}>
            Get involved
          </h2>
          <ul className="grid gap-6 md:grid-cols-3">
            {GET_INVOLVED.map(({ key, title, body, cta, href, external, Icon }) => (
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
        </div>
      </div>
    </section>
  )
}
