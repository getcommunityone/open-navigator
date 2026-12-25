// Restored from the home page before #4260 (owner, 2026-12-25): How it works, Our Impact and Our Mission.
import { Link, useNavigate } from 'react-router-dom'
import { useLocation as useLocationContext } from '../../contexts/LocationContext'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

const TEAL = '#0f766e'
const TEAL_DARK = '#115e59'
const INK = '#1c1917'

export default function HomeAbout() {
  const navigate = useNavigate()
  const { location } = useLocationContext()
  return (
    <>
      {/* ── How It Works (ported from the original home page, restyled for v9).
          Header format matches the sibling "Our Impact" section: section name as
          the centered <h2>, no mono eyebrow. ── */}
      <section id="how-it-works" className="v9-section-full" style={{ background: '#fff', borderTop: '1px solid #e7e5e4', padding: '40px 24px', scrollMarginTop: 'calc(var(--site-header-h, 104px) - 32px)' }}>
        <div style={{ maxWidth: 1180, margin: '0 auto' }}>
          <div style={{ textAlign: 'center', maxWidth: 720, margin: '0 auto 18px' }}>
            <h2 className="font-display" style={{ fontSize: 'clamp(26px, 3.6vw, 34px)', fontWeight: 800, margin: 0, color: INK }}>
              How it works
            </h2>
            <p style={{ fontSize: 15, color: '#57534e', lineHeight: 1.45, marginTop: 8 }}>
              Take real action on local issues — starting with your personal impact. Choose a cause, make a plan,
              find help when someone needs direct support, track the decisions that matter, and build on open data.
            </p>
          </div>


          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 14, alignItems: 'stretch' }}>
            {([
              {
                icon: '📍', title: 'Choose a cause, topic, place or question', hash: 'explore-causes',
                items: [
                  { kind: 'check', label: 'School Quality' },
                  { kind: 'check', label: 'Property Taxes' },
                  // The reader's own place (#1047), never a hard-coded one.
                  { kind: 'check', label: location?.city ? `${location.city} Schools` : 'Local Schools' },
                  { kind: 'check', label: 'Traffic & Roads' },
                  { kind: 'arrow', label: 'Why are my taxes rising?' },
                ],
              },
              {
                icon: '💚', title: 'Find help & allies', hash: 'explore-find-help',
                items: [
                  { kind: 'check', label: 'Find Allies on Issues' },
                  { kind: 'check', label: 'Neighborhood Groups' },
                  { kind: 'check', label: 'Advocacy Support' },
                  { kind: 'check', label: 'Local Networks' },
                  { kind: 'arrow', label: 'Family Resources' },
                ],
              },
              {
                icon: '📊', title: 'Track decisions', hash: 'explore-track-decisions',
                items: [
                  { kind: 'check', label: 'School Board Votes' },
                  { kind: 'check', label: 'Neighborhood Changes' },
                  { kind: 'check', label: 'Public Safety' },
                  { kind: 'check', label: 'New Developments Near Me' },
                ],
              },
              {
                icon: '🧩', title: 'Build with data', hash: 'explore-build',
                items: [
                  { kind: 'check', label: 'Local Trends' },
                  { kind: 'check', label: 'Impact Maps' },
                  { kind: 'arrow', label: 'Easy Tools' },
                ],
              },
            ] as { icon: string; title: string; hash: string; items: { kind: 'check' | 'arrow' | 'note'; label: string }[] }[]).map((step) => (
              <button
                key={step.title}
                onClick={() => navigate(`/explore#${step.hash}`)}
                style={{ textAlign: 'left', background: '#fff', border: '1px solid #e7e5e4', borderRadius: 14, padding: 15, cursor: 'pointer', fontFamily: 'inherit', display: 'flex', flexDirection: 'column', gap: 0, boxShadow: '0 1px 2px rgba(28,25,23,0.04)' }}
              >
                <span style={{ width: 36, height: 36, borderRadius: 10, background: '#f0fdfa', display: 'grid', placeItems: 'center', fontSize: 18, marginBottom: 9 }}>
                  {step.icon}
                </span>
                <span className="font-display" style={{ fontSize: 16, fontWeight: 700, color: INK, lineHeight: 1.25 }}>{step.title}</span>
                <ul style={{ listStyle: 'none', margin: '9px 0 0', padding: 0, display: 'flex', flexDirection: 'column', gap: 5 }}>
                  {step.items.map((it) => (
                    <li
                      key={it.label}
                      style={{
                        display: 'flex',
                        alignItems: 'flex-start',
                        gap: 7,
                        fontSize: 13,
                        lineHeight: 1.4,
                        color: it.kind === 'arrow' ? TEAL_DARK : it.kind === 'note' ? '#78716c' : '#44403c',
                        fontWeight: it.kind === 'arrow' ? 700 : it.kind === 'note' ? 600 : 400,
                      }}
                    >
                      <span aria-hidden style={{ flexShrink: 0, color: it.kind === 'arrow' ? TEAL_DARK : it.kind === 'note' ? '#78716c' : '#047857', fontWeight: 700 }}>
                        {it.kind === 'arrow' ? '→' : it.kind === 'note' ? '•' : '✓'}
                      </span>
                      <span>{it.label}</span>
                    </li>
                  ))}
                </ul>
              </button>
            ))}
          </div>

          <div style={{ textAlign: 'center', marginTop: 18, fontSize: 15, color: '#57534e' }}>
            <span style={{ fontWeight: 700, color: INK }}>Ready to act?</span>{' '}
            Show up at meetings · Write letters · Change the process
          </div>
          <p style={{ textAlign: 'center', marginTop: 14 }}>
            <Link to="/how-it-works/sources" style={{ color: TEAL_DARK, fontWeight: 700, textDecoration: 'underline' }}>
              Where our information comes from
            </Link>
          </p>
          <p data-neutral-line="" style={{ fontSize: 14, color: '#44403c', textAlign: 'center', maxWidth: '46em', margin: '8px auto 0' }}>
            {NEUTRAL_LINE}
          </p>
        </div>
      </section>

      {/* ── Our Impact / Our Mission (ported from the original home page) ── */}
      <section id="impact" className="v9-section-full" style={{ background: '#fafaf9', borderTop: '1px solid #e7e5e4', padding: '56px 24px', scrollMarginTop: 'calc(var(--site-header-h, 104px) - 32px)' }}>
        <div style={{ maxWidth: 1180, margin: '0 auto' }}>
          <div style={{ textAlign: 'center', marginBottom: 32 }}>
            <h2 className="font-display" style={{ fontSize: 'clamp(26px, 3.6vw, 34px)', fontWeight: 800, margin: 0, color: INK }}>
              Our Impact
            </h2>
            <p style={{ fontSize: 16, color: '#57534e', margin: '12px auto 18px', maxWidth: 640 }}>
              One platform connecting residents, leaders, and funders to what&apos;s really happening on the ground.
            </p>
            <button
              onClick={() => window.open('/pdf/c1_strategic_plan.pdf', '_blank', 'noopener')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 8, background: TEAL, color: '#fff', border: 'none', borderRadius: 999, padding: '11px 22px', fontSize: 14.5, fontWeight: 700, cursor: 'pointer', fontFamily: 'inherit' }}
            >
              📄 View Our Strategic Plan
            </button>
          </div>

          <div style={{ maxWidth: 720, margin: '0 auto', textAlign: 'center', background: '#fff', border: '1px solid #e7e5e4', borderRadius: 18, padding: '36px 28px' }}>
            <h3 className="font-display" style={{ fontSize: 'clamp(22px, 3vw, 28px)', fontWeight: 800, margin: 0, color: INK }}>
              Our Mission
            </h3>
            <p style={{ fontSize: 15, color: '#57534e', margin: '10px 0 14px', fontWeight: 600 }}>
              CommunityOne: One Map for Every Community
            </p>
            <p style={{ fontSize: 15.5, color: '#44403c', lineHeight: 1.6, marginBottom: 12 }}>
              Every person deserves to find the help they need and have a voice in the decisions that shape their lives.
              But public resources are scattered, gaps go unseen, and communities are left navigating alone.
            </p>
            <p style={{ fontSize: 15.5, color: '#44403c', lineHeight: 1.6, marginBottom: 22 }}>
              CommunityOne changes that. One platform connects residents, leaders, and funders to what&apos;s really
              happening on the ground — so every community can be seen.
            </p>
            <button
              onClick={() => navigate('/explore')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 8, background: INK, color: '#fff', border: 'none', borderRadius: 10, padding: '11px 20px', fontSize: 14.5, fontWeight: 700, cursor: 'pointer', fontFamily: 'inherit' }}
            >
              Start Exploring →
            </button>
          </div>
        </div>
      </section>
    </>
  )
}
