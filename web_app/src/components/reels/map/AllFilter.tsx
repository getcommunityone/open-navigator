// What the All meetings view of the Topic map is narrowed to: a topic, and how far back. It opens on the topic Reels plays.
import { themeLabel } from '../../../lib/themeLabel'
import { sinceFor, WHENS, type When } from '../../../utils/reelMap'
import { useReelsOverview } from './useReelsOverview'

const select = 'min-h-[44px] rounded-lg border border-[#44524f] bg-[#16211f] px-2 text-[14px] sm:px-3 sm:text-[15px] font-semibold text-white'

export default function AllFilter({ theme, onTheme, when, onWhen, places }: {
  theme: string | null
  onTheme: (theme: string | null) => void
  when: When
  onWhen: (when: When) => void
  /** The towns counted; left out, every town. */
  places?: readonly string[]
}) {
  // The topics and their counts follow the dates, whatever topic is chosen.
  const { data, isPlaceholderData } = useReelsOverview(null, sinceFor(when), places)
  const themes = (data?.themes ?? []).flatMap((t) => {
    const label = themeLabel(t.theme)
    return label ? [{ theme: t.theme, label, count: t.moments as number }] : []
  })
  // A topic with nothing in the dates chosen is still the one chosen.
  if (theme && !themes.some((t) => t.theme === theme)) themes.push({ theme, label: themeLabel(theme) ?? theme, count: 0 })
  return (
    <div className="mt-2 flex gap-2">
      <select aria-label="Topic" value={theme ?? ''} onChange={(e) => onTheme(e.target.value || null)} data-testid="map-topic-menu" className={`${select} w-full min-w-0 flex-1`}>
        <option value="">All topics</option>
        {themes.map((t) => (
          <option key={t.theme} value={t.theme}>{data && !isPlaceholderData ? `${t.label} (${t.count.toLocaleString('en-US')})` : t.label}</option>
        ))}
      </select>
      <select aria-label="Dates" value={when} onChange={(e) => onWhen(e.target.value as When)} data-testid="map-when" className={`${select} shrink-0`}>
        {WHENS.map((w) => <option key={w.value} value={w.value}>{w.label}</option>)}
      </select>
    </div>
  )
}
