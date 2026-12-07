import { useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { useTopicConferences } from '../../hooks/useTopicConferences'
import { conferenceCities, conferenceDates, conferencePlace } from '../../utils/topicConferences'
import './ConferencesPanel.css'

interface Props {
  topic: string
  stateCode?: string | null
  /** The scope label, matching the page's filter ("National", "California"). */
  scopeLabel: string
}

const FIRST_ITEMS = 8
const fmt = (n: number) => n.toLocaleString('en-US')
const PIN = '#0f766e'

/**
 * Homelessness and housing conferences (#2189): a map with one pin per city and a dated list. Each conference links
 * its organizer's site, and the list credits CoC Alliance, where it was read from (#2181).
 */
export default function ConferencesPanel({ topic, stateCode, scopeLabel }: Props) {
  const q = useTopicConferences(topic, stateCode)
  const [showAll, setShowAll] = useState(false)
  const where = stateCode ? `${scopeLabel} and national` : scopeLabel
  const title = <p className="sc-h">Conferences · {where}</p>
  if (q.isLoading) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note" role="status">Loading conferences…</p>
      </div>
    )
  }
  if (q.isError || !q.data) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note">Conferences could not be loaded right now.</p>
      </div>
    )
  }
  const d = q.data
  if (!d.available || d.total === 0) {
    return (
      <div className="sc-block">
        {title}
        <p className="sc-note" role="status">No upcoming conference on record.</p>
      </div>
    )
  }
  const pins = conferenceCities(d.conferences)
  const items = showAll ? d.conferences : d.conferences.slice(0, FIRST_ITEMS)
  const checked = d.last_updated ? new Date(d.last_updated).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' }) : null
  return (
    <div className="sc-block cf">
      {title}
      <div className="cf-map" data-testid="conference-map">
        <MapContainer center={[39.5, -98.35]} zoom={3} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {pins.map((p) => (
            <CircleMarker
              key={p.key}
              center={[p.latitude, p.longitude]}
              radius={Math.min(6 + 2 * p.conferences.length, 16)}
              pathOptions={{ color: '#fff', weight: 2, fillColor: PIN, fillOpacity: 0.9 }}
            >
              <Popup>
                <div className="cf-pop">
                  <strong>{p.label}</strong>
                  {p.conferences.map((c) => (
                    <p key={c.conference_id}>
                      {conferenceDates(c)}: {c.conference_name}
                    </p>
                  ))}
                </div>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>
      </div>
      <p className="sc-note">
        {fmt(pins.length)} {pins.length === 1 ? 'city' : 'cities'} on the map. Tap a pin to see its conferences.
        {d.unmapped.length > 0 ? ` Not on the map: ${d.unmapped.join(', ')} (city not posted yet).` : ''}
      </p>
      <ol className="cf-list" data-testid="conference-list">
        {items.map((c) => (
          <li key={c.conference_id} className="cf-item">
            <span className="cf-when">{conferenceDates(c)}</span>
            <div>
              <p className="cf-name">
                {c.website_url ? (
                  <a href={c.website_url} target="_blank" rel="noopener noreferrer">
                    {c.conference_name}
                  </a>
                ) : (
                  c.conference_name
                )}
                {c.scope === 'national' && <span className="cf-tag">National</span>}
              </p>
              <p className="cf-meta">
                {[c.organizer_name, [c.venue_name, conferencePlace(c)].filter(Boolean).join(', ')].filter(Boolean).join(' · ')}
              </p>
            </div>
          </li>
        ))}
      </ol>
      {d.conferences.length > FIRST_ITEMS && (
        <button type="button" className="lm-chip" onClick={() => setShowAll((v) => !v)}>
          {showAll ? 'Show fewer' : `Show all ${fmt(d.conferences.length)}`}
        </button>
      )}
      <p className="sc-note">
        From the{' '}
        <a href={d.source_url ?? 'https://cocalliance.org/conferences/'} target="_blank" rel="noopener noreferrer">
          {d.source_name ?? 'CoC Alliance'} conference list
        </a>
        {checked ? `, read ${checked}` : ''}. Dates come from each organizer; check their site before you book travel.
      </p>
    </div>
  )
}
