import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'

// What the Search page offers before a search (#4138): the questions being discussed most and the four browse lists, each
// with its own real counts. Both were on the home page until home became three doors.

const TEAL = '#0f766e'
const TEAL_DARK = '#115e59'
const INK = '#1c1917'

const CSS = `
.search-browse .v9-browse-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
  justify-content: center;
}
@media (min-width: 900px) {
  .search-browse .v9-browse-pills {
    flex-wrap: nowrap;
    gap: 8px;
  }
  .search-browse .v9-browse-pill-label { font-size: 15px !important; }
  .search-browse .v9-browse-pill-main { padding: 8px 4px 8px 10px !important; gap: 8px !important; }
  .search-browse .v9-browse-pill-badge-word { display: none; }
  .search-browse .v9-browse-pill-chev { padding: 0 10px !important; }
}
`

// One row from GET /api/browse/summary (categories[], pre-sorted by
// transcript_count desc with `place` always last — far right). transcript_count is a real
// distinct-transcript count; has_transcripts is false only for cause (no
// transcript linkage exists in the data).
interface BrowseSummaryCategory {
  entity_type: string
  label: string
  transcript_count: number
  entity_count: number
  has_transcripts: boolean
}

// Per-category lookup the browse cards read: the real transcript count, whether
// any transcripts are linked, and the API's ordering index (for card sort).
interface DirectorySummaryEntry {
  transcript_count: number
  has_transcripts: boolean
  order: number
}

interface DirectorySummary {
  byType: Record<string, DirectorySummaryEntry>
}

// One row from GET /api/browse/top-items — a single browseable item with its
// genuine distinct-transcript count. Drives the flyout previews so every
// dropdown row (including causes) shows a real transcript count.
interface BrowseTopItem {
  entity_id: string
  entity_name: string
  transcript_count: number
  // Nullable, as the API's BrowseTopItem: question/cause items have none; place/topic carry one.
  state_code?: string | null
}

// Maps each browse card's stable `key` to the API's entity_type so cards can
// pull their real count + ordering from the /browse/summary lookup.
const BROWSE_CARD_ENTITY_TYPE: Record<'questions' | 'topics' | 'causes' | 'places', string> = {
  questions: 'question',
  topics: 'topic',
  causes: 'cause',
  places: 'place',
}

/** Browse lists for a place: the state and city the page is filtered to, or the whole country with neither. */
export default function SearchBrowse({ stateCode, city }: { stateCode?: string; city?: string }) {
  const navigate = useNavigate()
  const national = !stateCode
  // The links carry exactly the place the page is filtered to; National carries none (#350).
  const activeScopeParams = (): URLSearchParams => {
    const p = new URLSearchParams()
    if (stateCode) p.set('state', stateCode)
    if (stateCode && city) p.set('city', city)
    return p
  }

  // Browse-card badges are a genuine distinct-transcript count per category,
  // served pre-sorted (transcript_count desc, place pinned far right) by /api/browse/summary.
  // We index by entity_type so each card can read its real count + ordering and
  // honor has_transcripts (cause has no transcript linkage → honest em-dash).
  const { data: directoryCounts } = useQuery<DirectorySummary>({
    queryKey: ['home-v9-directory-counts', stateCode, national],
    queryFn: async () => {
      const params: Record<string, string> = {}
      if (!national && stateCode) params.state = stateCode
      const res = await api
        .get('/browse/summary', { params })
        .then((r) => r.data as { categories?: BrowseSummaryCategory[] })
        .catch(() => null)
      const categories = res?.categories ?? []
      const byType: Record<string, DirectorySummaryEntry> = {}
      categories.forEach((c, index) => {
        byType[c.entity_type] = {
          transcript_count: c.transcript_count,
          has_transcripts: c.has_transcripts,
          order: index,
        }
      })
      return { byType }
    },
    staleTime: 5 * 60 * 1000,
  })

  // ── Browse-pill flyout state + top-item previews (REAL data only) ──
  // Exactly one flyout open at a time. On touch devices the pill toggles on
  // click; on hover-capable devices it opens on mouseenter.
  const [browseOpen, setBrowseOpen] = useState<'topics' | 'causes' | 'questions' | 'places' | null>(null)
  const [isTouch] = useState(
    () => typeof window !== 'undefined' && !!window.matchMedia?.('(hover: none)').matches,
  )

  // Flyout previews: the top ~5 items per browse category, each carrying its
  // REAL distinct-transcript count, from the canonical /api/browse/top-items
  // endpoint (ordered transcript_count desc). Sourcing all four categories —
  // including causes — from this one endpoint guarantees every dropdown row
  // shows a genuine transcript count. Causes are honestly 0: no cause↔transcript
  // linkage exists in the warehouse, so that 0 is real, not fabricated.
  // State-scoped (place/topic) when a state is selected.
  const { data: browseTopItems } = useQuery<Record<string, BrowseTopItem[]>>({
    queryKey: ['home-v9-browse-top-items', stateCode, national],
    queryFn: async () => {
      const fetchType = async (entityType: string): Promise<BrowseTopItem[]> => {
        const params: Record<string, string | number> = { entity_type: entityType, limit: 5 }
        if (!national && stateCode) params.state = stateCode
        const res = await api
          .get('/browse/top-items', { params })
          .then((r) => r.data as { items?: BrowseTopItem[] })
          .catch(() => null)
        return res?.items ?? []
      }
      const [topic, question, place, cause] = await Promise.all([
        fetchType('topic'),
        fetchType('question'),
        fetchType('place'),
        fetchType('cause'),
      ])
      return { topic, question, place, cause }
    },
    staleTime: 30 * 60 * 1000,
  })

  return (
    <div className="search-browse" data-testid="search-browse">
      <style>{CSS}</style>
      {/* ── Trending questions (#151): the concrete, named policy questions
          lead the page — reviewers found them a stronger hook than the money
          banner. Same REAL /api/browse/top-items data as the Browse
          questions flyout; the row is hidden when there are none, and its
          label names the scope actually applied (state or nationwide). ── */}
      {(() => {
        const trending = (browseTopItems?.question ?? []).filter((q) => !!q.entity_name).slice(0, 5)
        if (trending.length === 0) return null
        return (
          <div className="v9-trending" style={{ maxWidth: 760, margin: '14px auto 0', textAlign: 'left' }}>
            <div className="font-mono-x" style={{ fontSize: 11, fontWeight: 600, letterSpacing: '0.01em', color: '#c2410c', marginBottom: 8 }}>
              <span aria-hidden="true">🔥 </span>Trending questions · {stateCode ? stateCode : 'Nationwide'}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {trending.map((q) => {
                // Carry exactly the scope the label names: the list comes
                // from a state-scoped query, so the link carries the state
                // (never the saved city) — a "Nationwide" row carries none.
                const p = new URLSearchParams()
                if (stateCode) p.set('state', stateCode)
                p.set('question_id', q.entity_id)
                return (
                  <Link
                    key={q.entity_id}
                    to={`/policy-questions?${p.toString()}`}
                    style={{ display: 'inline-block', padding: '8px 14px', borderRadius: 999, background: '#fff', border: '1px solid #fed7aa', color: INK, fontSize: 14, fontWeight: 600, lineHeight: 1.35, textDecoration: 'none' }}
                  >
                    {q.entity_name}
                  </Link>
                )
              })}
            </div>
          </div>
        )
      })()}

      {/* ── Browse pills: dropdown flyout previews, right under the search.
          Each pill previews its top ~5 items (questions/topics/causes) from
          the warehouse — no fabricated rows. ── */}
      <div className="v9-browse-pills">
        {[
          {
            key: 'questions' as const,
            name: 'Browse questions',
            icon: '⚖️',
            count: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.questions]?.transcript_count ?? null,
            hasTranscripts: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.questions]?.has_transcripts ?? true,
            order: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.questions]?.order ?? Number.MAX_SAFE_INTEGER,
            to: '/policy-questions',
            seeAllLabel: 'questions',
            desc: 'Open policy questions across jurisdictions.',
            header: '📌 Pinned questions',
            items: (browseTopItems?.question ?? [])
              .filter((q) => !!q.entity_name)
              .map((q) => ({
                key: q.entity_id,
                label: q.entity_name,
                transcripts: q.transcript_count,
                onSelect: () => {
                  const p = activeScopeParams()
                  p.set('question_id', q.entity_id)
                  navigate(`/policy-questions?${p.toString()}`)
                },
              })),
          },
          {
            key: 'topics' as const,
            name: 'Browse topics',
            icon: '🗂️',
            count: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.topics]?.transcript_count ?? null,
            hasTranscripts: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.topics]?.has_transcripts ?? true,
            order: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.topics]?.order ?? Number.MAX_SAFE_INTEGER,
            // Carry the ACTIVE scope into the Topics browse: city level
            // filters to the city, state level to the state, National (or
            // no location) → the full national catalog (#350).
            to: activeScopeParams().toString()
              ? `/browse-topics?${activeScopeParams().toString()}`
              : '/browse-topics',
            seeAllLabel: 'topics',
            desc: 'Everything discussed in public meetings.',
            header: 'Top topics',
            items: (browseTopItems?.topic ?? []).map((t) => ({
              key: t.entity_id,
              label: t.entity_name,
              transcripts: t.transcript_count,
              onSelect: () => {
                const p = activeScopeParams()
                p.set('topic_id', t.entity_id)
                navigate(`/browse-topics?${p.toString()}`)
              },
            })),
          },
          {
            key: 'causes' as const,
            name: 'Browse causes',
            icon: '💚',
            count: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.causes]?.transcript_count ?? null,
            hasTranscripts: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.causes]?.has_transcripts ?? true,
            order: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.causes]?.order ?? Number.MAX_SAFE_INTEGER,
            // Carry the ACTIVE scope into Browse Causes (same as Topics) so
            // the cause pills + decision cards land on the scope the user sees.
            to: activeScopeParams().toString()
              ? `/browse-causes?${activeScopeParams().toString()}`
              : '/browse-causes',
            seeAllLabel: 'causes',
            desc: 'Local nonprofits, grants & charitable work.',
            header: 'Top causes',
            items: (browseTopItems?.cause ?? []).map((c) => ({
              key: c.entity_id,
              label: c.entity_name,
              transcripts: c.transcript_count,
              onSelect: () => {
                const p = activeScopeParams()
                p.set('cause_id', c.entity_id)
                navigate(`/browse-causes?${p.toString()}`)
              },
            })),
          },
          {
            key: 'places' as const,
            name: 'Browse places',
            icon: '📍',
            count: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.places]?.transcript_count ?? null,
            hasTranscripts: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.places]?.has_transcripts ?? true,
            order: directoryCounts?.byType[BROWSE_CARD_ENTITY_TYPE.places]?.order ?? Number.MAX_SAFE_INTEGER,
            // Carry the ACTIVE scope into the Places browse so it lands
            // pre-filtered (e.g. city level "Atlanta" → ?state=GA&city=Atlanta).
            // National scope → plain /jurisdictions browse (#350).
            to: (() => {
              const qs = activeScopeParams().toString()
              return qs ? `/jurisdictions?${qs}` : '/jurisdictions'
            })(),
            seeAllLabel: 'places',
            desc: 'Cities, counties & districts with public records.',
            header: 'Top places',
            items: (browseTopItems?.place ?? []).map((p) => ({
              key: p.entity_id,
              label: p.entity_name,
              transcripts: p.transcript_count,
              onSelect: () => {
                const params = new URLSearchParams()
                if (p.state_code) params.set('state', p.state_code)
                params.set('city', p.entity_name)
                params.set('geoid', p.entity_id)
                navigate(`/jurisdictions?${params.toString()}`)
              },
            })),
          },
        ]
          // Order the cards to match the API's category ordering
          // (transcript_count desc, `place` pinned far right). Unknown/missing
          // entity types fall to the end via Number.MAX_SAFE_INTEGER.
          .slice()
          .sort((a, b) => a.order - b.order)
          .map((b) => {
          const open = browseOpen === b.key
          return (
            <div
              key={b.key}
              style={{ position: 'relative' }}
              onMouseEnter={isTouch ? undefined : () => setBrowseOpen(b.key)}
              onMouseLeave={isTouch ? undefined : () => setBrowseOpen((p) => (p === b.key ? null : p))}
            >
              {/* One visual pill, two actions: the main area drills down to
                  the full page; the chevron toggles the preview combo. Hover
                  also opens the combo on desktop (handlers on the wrapper). */}
              <div
                style={{ display: 'flex', alignItems: 'stretch', background: '#fff', border: `1px solid ${open ? TEAL : '#e7e5e4'}`, boxShadow: open ? '0 4px 12px rgba(28,25,23,0.07)' : 'none', borderRadius: 999, overflow: 'hidden', transition: 'border-color 120ms ease, box-shadow 120ms ease' }}
              >
                <button
                  title={b.desc}
                  onClick={() => navigate(b.to)}
                  className="v9-browse-pill-main"
                  style={{ background: 'none', border: 'none', padding: '9px 6px 9px 10px', cursor: 'pointer', fontFamily: 'inherit', display: 'flex', alignItems: 'center', gap: 10 }}
                >
                  <span className="font-display v9-browse-pill-label" style={{ fontSize: 16.5, fontWeight: 700, color: INK, whiteSpace: 'nowrap' }}>
                    {b.name}
                  </span>
                  {/* Badge = real distinct-transcript count for this
                      category (from /api/browse/summary). The unit is made
                      explicit so the number reads as transcripts, not an
                      ambiguous tally. Causes have no transcript linkage in
                      the data → honest em-dash, never a fabricated "0". */}
                  {b.hasTranscripts && b.count != null && b.count > 0 ? (
                    <span
                      className="font-mono-x"
                      title={`${b.count.toLocaleString('en-US')} meetings`}
                      aria-label={`${b.count.toLocaleString('en-US')} meetings`}
                      style={{ display: 'inline-flex', alignItems: 'baseline', gap: 4, fontSize: 11, fontWeight: 600, background: '#f5f5f4', border: '1px solid #e7e5e4', borderRadius: 999, padding: '1px 8px', color: '#57534e' }}
                    >
                      {b.count.toLocaleString('en-US')}
                      <span className="v9-browse-pill-badge-word" style={{ fontSize: 9.5, fontWeight: 600, color: '#78716c', letterSpacing: '0.01em' }}>
                        meetings
                      </span>
                    </span>
                  ) : (
                    !b.hasTranscripts && (
                      <span
                        className="font-mono-x"
                        title="No linked transcripts yet"
                        aria-label="No linked transcripts yet"
                        style={{ fontSize: 11, fontWeight: 600, background: '#f5f5f4', border: '1px solid #e7e5e4', borderRadius: 999, padding: '1px 8px', color: '#78716c' }}
                      >
                        —
                      </span>
                    )
                  )}
                </button>
                <button
                  className="v9-browse-pill-chev"
                  aria-label={open ? `Hide top ${b.seeAllLabel}` : `Show top ${b.seeAllLabel}`}
                  aria-expanded={open}
                  aria-haspopup="true"
                  onClick={() => setBrowseOpen((p) => (p === b.key ? null : b.key))}
                  style={{ background: open ? '#f0fdfa' : 'none', border: 'none', borderLeft: '1px solid #f0efed', padding: '0 12px', cursor: 'pointer', fontFamily: 'inherit', color: TEAL_DARK, fontWeight: 700, fontSize: 11, display: 'flex', alignItems: 'center' }}
                >
                  {open ? '▴' : '▾'}
                </button>
              </div>

              {open && b.items.length > 0 && (
                <div
                  role="menu"
                  aria-label={b.name}
                  style={{
                    position: 'absolute',
                    top: '100%',
                    left: '50%',
                    transform: 'translateX(-50%)',
                    zIndex: 55,
                    width: b.key === 'questions' ? 330 : 280,
                    maxWidth: 'calc(100vw - 32px)',
                    // Transparent bridge over the gap so the cursor can travel
                    // from the pill into the menu without tripping mouseleave.
                    paddingTop: 6,
                    textAlign: 'left',
                  }}
                >
                  <div
                    style={{
                      background: '#fff',
                      border: '1px solid #e7e5e4',
                      borderRadius: 12,
                      boxShadow: '0 10px 30px rgba(28,25,23,0.14)',
                      overflow: 'hidden',
                    }}
                  >
                    <div className="font-mono-x" style={{ fontSize: 10, fontWeight: 600, letterSpacing: '0.01em', color: b.key === 'questions' ? '#c2410c' : '#78716c', padding: '11px 16px 7px' }}>
                      {b.header}
                    </div>
                    {b.items.map((it) => (
                      <button
                        key={it.key}
                        role="menuitem"
                        onClick={() => {
                          setBrowseOpen(null)
                          it.onSelect()
                        }}
                        style={{ display: 'flex', alignItems: 'center', gap: 9, width: '100%', textAlign: 'left', background: 'none', border: 'none', borderTop: '1px solid #f5f5f4', padding: '9px 16px', cursor: 'pointer', fontFamily: 'inherit', fontSize: 13.5, color: INK }}
                        onMouseEnter={(e) => (e.currentTarget.style.background = '#fafaf9')}
                        onMouseLeave={(e) => (e.currentTarget.style.background = 'none')}
                      >
                        {/* Wrap to at most two lines (then ellipsize) rather
                            than single-line truncation — question prompts are
                            full sentences and were getting cut mid-word.
                            minWidth:0 lets the flex child actually wrap. */}
                        <span
                          style={{
                            flex: 1,
                            minWidth: 0,
                            display: '-webkit-box',
                            WebkitLineClamp: 2,
                            WebkitBoxOrient: 'vertical',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            lineHeight: 1.35,
                          }}
                        >
                          {it.label}
                        </span>
                        {/* Real distinct-transcript count for this item
                            (from /api/browse/top-items). Shown for every
                            category including causes — causes are genuinely
                            0 (no transcript linkage), an honest real value. */}
                        <span
                          className="font-mono-x"
                          title={`${it.transcripts.toLocaleString('en-US')} transcripts`}
                          style={{ flexShrink: 0, display: 'inline-flex', alignItems: 'baseline', gap: 3, fontSize: 11, fontWeight: 600, color: '#78716c' }}
                        >
                          {it.transcripts.toLocaleString('en-US')}
                          <span style={{ fontSize: 9, fontWeight: 600, letterSpacing: '0.01em' }}>tx</span>
                        </span>
                      </button>
                    ))}
                    <button
                      onClick={() => {
                        setBrowseOpen(null)
                        navigate(b.to)
                      }}
                      style={{ display: 'block', width: '100%', textAlign: 'left', background: '#fafaf9', border: 'none', borderTop: '1px solid #e7e5e4', padding: '10px 16px', cursor: 'pointer', fontFamily: 'inherit', fontSize: 12.5, fontWeight: 600, color: TEAL_DARK }}
                    >
                      {/* The badge count is a transcript count, not an
                          entity count, so it is intentionally omitted from
                          this "Browse all {entity}" label to avoid
                          mislabeling transcripts as the entity. */}
                      Browse all {b.seeAllLabel} →
                    </button>
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>

    </div>
  )
}
