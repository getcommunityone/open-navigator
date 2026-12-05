import { useEffect, useMemo, useState } from 'react'
import { SETTLE_LIMIT_MS, SETTLE_START, settleScreens, settledIds, type SettleState } from '../utils/settleScreens'

/**
 * The ids a story builds (#1757). On a wide screen (`settle` true) the list is held whole until every deciding request
 * has answered or the time limit passes, so the pinned layout rebuilds once or twice, not at every drop. Elsewhere the
 * live ids pass straight through (nothing rebuilds there). `resetKey` names the story and scope; a new one starts over.
 */
export function useSettledScreens(opts: { settle: boolean; resetKey: string; holdIds: string[]; keptIds: string[]; ready: boolean }): string[] {
  const { settle, resetKey, holdIds, keptIds, ready } = opts
  const [slot, setSlot] = useState<{ key: string; state: SettleState; timedOut: boolean }>({ key: resetKey, state: SETTLE_START, timedOut: false })
  const current = slot.key === resetKey ? slot : { key: resetKey, state: SETTLE_START, timedOut: false }
  const keptKey = keptIds.join()
  useEffect(() => {
    if (!settle) return
    const t = window.setTimeout(() => setSlot((p) => ({ ...(p.key === resetKey ? p : { key: resetKey, state: SETTLE_START }), key: resetKey, timedOut: true })), SETTLE_LIMIT_MS)
    return () => window.clearTimeout(t)
  }, [settle, resetKey])
  useEffect(() => {
    if (!settle) return
    setSlot((p) => {
      const base = p.key === resetKey ? p : { key: resetKey, state: SETTLE_START, timedOut: false }
      const next = settleScreens(base.state, { keptIds, ready, timedOut: base.timedOut })
      return next === base.state && base === p ? p : { ...base, state: next }
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [settle, resetKey, keptKey, ready, current.timedOut])
  const holdKey = holdIds.join()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  return useMemo(() => (settle ? settledIds(current.state, holdIds) : keptIds), [settle, current.state, holdKey, keptKey])
}
