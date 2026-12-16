import { useCallback, useId, useState } from 'react'
import { recordDrillScope, type StoryScope, type StoryStat } from '../../utils/dataStory'
import { isRecordDrillKind, type RecordDrillKind } from '../../api/storyDrill'
import Odometer from './Odometer'
import { useScreenActive } from './ActiveScreen'
import { DrillValue, KpiDrillSheet, isDrillable } from './KpiDrill'

/**
 * A row of large, real counts (each straight from an endpoint's own totals; a missing or zero count is never passed in).
 * With a `scope`, each count that has a list behind it (meeting passages, agendas, jobs claims, sites, projects; #1292) is
 * a button that opens those records, and the list adds up to the count. Meetings stay plain: when readings are known
 * (#2077) that tile counts read meetings, which no list serves yet.
 */
export default function StatRow({
  stats,
  label,
  roll = true,
  screenId,
  scope,
}: {
  stats: StoryStat[]
  label: string
  roll?: boolean
  screenId?: string
  scope?: StoryScope
}) {
  // On a story screen the count rolls while its screen is the one in view, read here so the screen need not redraw for it.
  const live = useScreenActive(screenId, roll)
  const play = screenId == null ? roll : live
  const [open, setOpen] = useState<RecordDrillKind | null>(null)
  const sheetId = useId()
  const close = useCallback(() => setOpen(null), [])
  const openStat = open ? stats.find((s) => s.key === open) : undefined
  return (
    <>
      <dl className="stance-stats" aria-label={label}>
        {stats.map((s) => {
          const kind = scope && isRecordDrillKind(s.key) && isDrillable(s.value) ? s.key : null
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
          drill={{ kind: open }}
          title={openStat.label.replace(/^./, (c) => c.toUpperCase()).replace(/,.*$/, '')}
          scope={recordDrillScope(open, scope).drill}
          scopeLabel={recordDrillScope(open, scope).label}
          onClose={close}
        />
      )}
    </>
  )
}
