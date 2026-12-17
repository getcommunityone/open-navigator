import { useCallback, useId, useState } from 'react'
import { recordDrillScope, storyScopeLabel, type StoryScope, type StoryStat } from '../../utils/dataStory'
import { isRecordDrillKind, type DrillKind, type DrillScope, type RecordDrillKind } from '../../api/storyDrill'
import Odometer from './Odometer'
import { useScreenActive } from './ActiveScreen'
import { DrillValue, KpiDrillSheet, isDrillable } from './KpiDrill'

/**
 * A row of large, real counts (each straight from an endpoint's own totals; a missing or zero count is never passed in).
 * With a `scope`, each count that has a list behind it (meeting passages, agendas, jobs claims, sites, projects; #1292) is
 * a button that opens those records, and the list adds up to the count. With a `meetingsTopic` (`meetingsDrillTopic`), the
 * meetings count opens the topic's counted meetings for the nation or the state; otherwise it stays plain.
 */
export default function StatRow({
  stats,
  label,
  roll = true,
  screenId,
  scope,
  meetingsTopic = null,
}: {
  stats: StoryStat[]
  label: string
  roll?: boolean
  screenId?: string
  scope?: StoryScope
  meetingsTopic?: string | null
}) {
  // On a story screen the count rolls while its screen is the one in view, read here so the screen need not redraw for it.
  const live = useScreenActive(screenId, roll)
  const play = screenId == null ? roll : live
  const [open, setOpen] = useState<RecordDrillKind | 'meetings' | null>(null)
  const sheetId = useId()
  const close = useCallback(() => setOpen(null), [])
  const openStat = open ? stats.find((s) => s.key === open) : undefined
  return (
    <>
      <dl className="stance-stats" aria-label={label}>
        {stats.map((s) => {
          const kind = scope && isDrillable(s.value) ? statDrillKind(s.key, meetingsTopic) : null
          return (
            <div key={s.key} data-stat={s.key}>
              <dt>{s.label}</dt>
              <dd>
                <DrillValue
                  drillable={kind != null}
                  label={s.label}
                  open={open === kind}
                  controls={sheetId}
                  onToggle={() => kind && setOpen(open === kind ? null : kind)}
                >
                  <Odometer text={s.value.toLocaleString('en-US')} play={play} />
                </DrillValue>
              </dd>
            </div>
          )
        })}
      </dl>
      {scope && open && openStat && (
        <KpiDrillSheet
          id={sheetId}
          drill={statDrill(open, meetingsTopic)}
          title={openStat.label.replace(/^./, (c) => c.toUpperCase()).replace(/,.*$/, '')}
          scope={statDrillScope(open, scope).drill}
          scopeLabel={statDrillScope(open, scope).label}
          onClose={close}
        />
      )}
    </>
  )
}

/** Which list a count opens, or null: the record counts always, the meetings count only with a topic (#1292). */
export function statDrillKind(key: string, meetingsTopic: string | null): RecordDrillKind | 'meetings' | null {
  if (isRecordDrillKind(key)) return key
  return key === 'meetings' && meetingsTopic ? 'meetings' : null
}

function statDrill(kind: RecordDrillKind | 'meetings', meetingsTopic: string | null): DrillKind {
  // statDrillKind gives 'meetings' only with a topic.
  return kind === 'meetings' && meetingsTopic ? { kind: 'meetings', topic: meetingsTopic } : { kind: kind as RecordDrillKind }
}

/** The meetings list is for the nation or the state (a city scope never opens it); the records keep their own scope. */
function statDrillScope(kind: RecordDrillKind | 'meetings', scope: StoryScope): { drill: DrillScope; label: string } {
  if (kind === 'meetings') return { drill: { stateCode: scope.stateCode, city: null }, label: storyScopeLabel(scope) }
  return recordDrillScope(kind, scope)
}
