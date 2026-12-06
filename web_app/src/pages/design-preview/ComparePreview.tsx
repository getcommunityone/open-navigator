// /design-preview (#2034): switch between the three homepage concepts in place, at desktop, tablet or phone width.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ExternalLink, Monitor, Smartphone, Tablet } from 'lucide-react'
import { BrandBar, PreviewStrip } from './parts'
import { useNoIndex } from './previewUtils'
import { usePreviewScope } from './previewData'

const CONCEPTS = [
  { id: 'search', name: 'A · Search first', blurb: 'One question and an address box, then answers with their sources beside them.' },
  { id: 'map', name: 'B · Map first', blurb: 'Pick a topic, then a state on the map. The cards beside it follow your choice.' },
  { id: 'stories', name: 'C · Story first', blurb: 'An editorial lead story with address search above the fold, so every story becomes local.' },
] as const

const DEVICES = [
  { id: 'desktop', label: 'Desktop', w: 1440, h: 900, Icon: Monitor },
  { id: 'tablet', label: 'Tablet', w: 768, h: 1024, Icon: Tablet },
  { id: 'mobile', label: 'Mobile', w: 390, h: 844, Icon: Smartphone },
] as const

export default function ComparePreview() {
  useNoIndex('Compare concepts')
  const scope = usePreviewScope()
  const [concept, setConcept] = useState<(typeof CONCEPTS)[number]['id']>('stories')
  const [device, setDevice] = useState<(typeof DEVICES)[number]['id']>('desktop')
  const d = DEVICES.find((x) => x.id === device)!
  const c = CONCEPTS.find((x) => x.id === concept)!
  const src = `/design-preview/${concept}${scope.query()}`

  return (
    <div className="c1">
      <PreviewStrip scope={scope} />
      <BrandBar scope={scope} />
      <main id="main-content" className="c1-wrap" style={{ maxWidth: 1520, paddingTop: 24, paddingBottom: 40 }}>
        <p className="c1-kicker">Homepage design preview</p>
        <h1 className="c1-display-lg" style={{ fontSize: 'clamp(26px,3vw,36px)', margin: '4px 0 6px' }}>
          Compare the three concepts
        </h1>
        <p className="c1-small" style={{ margin: '0 0 20px', maxWidth: '60em' }}>
          Every figure is live from the CommunityOne API. A card marked “Sample, not real data” shows only when the API is
          offline or has nothing for the chosen place. The live homepage is unchanged.
        </p>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
          <div role="radiogroup" aria-label="Concept" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {CONCEPTS.map((x) => (
              <button
                key={x.id}
                type="button"
                role="radio"
                aria-checked={concept === x.id}
                className={`c1-pill${concept === x.id ? ' is-active' : ''}`}
                onClick={() => setConcept(x.id)}
              >
                {x.name}
              </button>
            ))}
          </div>
          <div role="radiogroup" aria-label="Screen size" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {DEVICES.map(({ id, label, w, h, Icon }) => (
              <button
                key={id}
                type="button"
                role="radio"
                aria-checked={device === id}
                className={`c1-pill${device === id ? ' is-active' : ''}`}
                onClick={() => setDevice(id)}
              >
                <Icon aria-hidden="true" />
                {label} <span className="c1-caption" style={{ color: 'inherit', opacity: 0.8 }}>{w}×{h}</span>
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', alignItems: 'baseline', marginBottom: 12 }}>
          <p style={{ margin: 0 }}>
            <strong style={{ color: 'var(--c1-ink)' }}>{c.name}.</strong> <span className="c1-small">{c.blurb}</span>
          </p>
          <Link to={src} className="c1-btn c1-btn-quiet">
            Open full page <ExternalLink size={14} aria-hidden="true" />
          </Link>
        </div>

        <div tabIndex={0} role="region" aria-label="Concept preview frame" style={{ overflowX: 'auto', background: 'var(--c1-sunken)', border: '1px solid var(--c1-hairline)', borderRadius: 16, padding: 16 }}>
          <iframe
            key={`${concept}-${device}`}
            title={`${c.name} at ${d.label} width`}
            src={src}
            style={{ display: 'block', margin: '0 auto', width: d.w, minWidth: 390, maxWidth: device === 'desktop' ? '100%' : undefined, height: Math.min(d.h, 900), border: '1px solid var(--c1-hairline-strong)', borderRadius: 12, background: '#fff' }}
          />
        </div>
      </main>
    </div>
  )
}
