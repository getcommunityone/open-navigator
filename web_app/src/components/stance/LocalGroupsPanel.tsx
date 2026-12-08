import { useTopicLocalGroups } from '../../hooks/useTopicLocalGroups'
import {
  groupsByState,
  linkKindLabel,
  localGroupsEmptyText,
  localGroupsFallbackNote,
  localGroupsScopeLabel,
} from '../../utils/topicLocalGroups'
import './LocalGroupsPanel.css'

interface Props {
  topic: string
  stateCode?: string | null
  city?: string | null
}

const SOURCE_URL = 'https://deflock.org/groups'

/**
 * Local groups organizing against Flock cameras (#2235): a list grouped by state, each name linking to the group's own
 * page. The scope label is the one the API answered for, so it always matches the list (it says so when a city fell back
 * to its state). Credits DeFlock, and says the groups are independent of it.
 */
export default function LocalGroupsPanel({ topic, stateCode, city }: Props) {
  const q = useTopicLocalGroups(topic, stateCode, city)
  if (q.isLoading) {
    return (
      <div className="sc-block">
        <p className="sc-h">Local groups</p>
        <p className="sc-note" role="status">Loading local groups…</p>
      </div>
    )
  }
  if (q.isError || !q.data) {
    return (
      <div className="sc-block">
        <p className="sc-h">Local groups</p>
        <p className="sc-note">Local groups could not be loaded right now.</p>
      </div>
    )
  }
  const d = q.data
  const fallback = localGroupsFallbackNote(d)
  const sections = groupsByState(d.groups)
  return (
    <div className="sc-block lg">
      <p className="sc-h">Local groups · {localGroupsScopeLabel(d)}</p>
      {fallback && <p className="sc-note" role="status">{fallback}</p>}
      {d.total === 0 ? (
        <p className="sc-note" role="status">{localGroupsEmptyText(d)}</p>
      ) : (
        sections.map((s) => (
          <section key={s.label} aria-label={s.label}>
            <h4 className="lg-state">{s.label}</h4>
            <ul className="lg-list" data-testid="local-groups-list">
              {s.groups.map((grp) => (
                <li key={grp.group_id} className="lg-item">
                  <p className="lg-name">
                    {grp.website_url ? (
                      <a href={grp.website_url} target="_blank" rel="noopener noreferrer">
                        {grp.name}
                      </a>
                    ) : (
                      grp.name
                    )}
                  </p>
                  {grp.area && <p className="lg-meta">{grp.area}</p>}
                  {grp.website_url && <span className="lg-kind">{linkKindLabel(grp.link_kind)}</span>}
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
      <p className="sc-note">
        List from{' '}
        <a href={d.source_url || SOURCE_URL} target="_blank" rel="noopener noreferrer">
          {d.source_name || 'DeFlock'}
        </a>
        . The groups are independently run and are not affiliated with DeFlock.
      </p>
    </div>
  )
}
