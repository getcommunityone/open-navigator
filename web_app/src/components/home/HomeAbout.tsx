// Restored from the home page before #4260 (owner, 2026-12-25): the How it works section, with Our Impact and Our Mission. No card grid (owner, 2026-12-25).
import { useNavigate } from 'react-router-dom'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

const TEAL = '#0f766e'
const INK = '#1c1917'

export default function HomeAbout() {
  const navigate = useNavigate()
  return (
    <>
      {/* ── Our Impact / Our Mission (ported from the original home page) ── */}
      <section id="how-it-works" className="v9-section-full" style={{ background: '#fafaf9', borderTop: '1px solid #e7e5e4', padding: '56px 24px', scrollMarginTop: 'calc(var(--site-header-h, 104px) - 32px)' }}>
        <div style={{ maxWidth: 1132, margin: '0 auto' }}>
          <div id="impact" style={{ textAlign: 'center', marginBottom: 32 }}>
            <h2 className="font-display" style={{ fontSize: 'clamp(26px, 3.6vw, 34px)', fontWeight: 800, margin: '0 0 28px', color: INK, textAlign: 'left', paddingLeft: 'clamp(8px, 2vw, 24px)' }}>
              How it works
            </h2>
            <h3 className="font-display" style={{ fontSize: 'clamp(22px, 3vw, 28px)', fontWeight: 800, margin: 0, color: INK }}>
              Our Impact
            </h3>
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
          {/* Small print only (owner, 2026-12-25). Home must still carry the line (#4881). */}
          <p data-neutral-line="" style={{ fontSize: 12, color: '#57534e', textAlign: 'center', maxWidth: '60em', margin: '20px auto 0' }}>
            {NEUTRAL_LINE}
          </p>
        </div>
      </section>
    </>
  )
}
