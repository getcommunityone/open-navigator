// The themes as circles (#5525): a bigger circle has more clips. Pressing one lists its clips.
import ChartFrame from '../../chart/ChartFrame'
import { bubbleSize, themesTitle } from '../../../utils/reelMap'
import { BUBBLE, BUBBLE_ON, DARK_FRAME } from './mapColors'

export interface ThemeCircle {
  theme: string
  label: string
  count: number
}

export default function ThemeBubbles({ themes, total, picked, onPick, said = '', topics = themes.length }: {
  themes: readonly ThemeCircle[]
  total: number
  picked: string | null
  onPick: (theme: string) => void
  /** The dates counted, for the title: "past 30 days". Empty for every date. */
  said?: string
  /** How many topics there are, when not all of them are drawn. */
  topics?: number
}) {
  const most = Math.max(0, ...themes.map((t) => t.count))
  return (
    <ChartFrame
      title={said ? `${themesTitle(themes, total, topics)} in the ${said}` : themesTitle(themes, total, topics)}
      titleAs="h3"
      legend={[
        { key: 'size', label: 'A bigger circle has more clips', color: BUBBLE, shape: 'dot' },
        ...(picked ? [{ key: 'on', label: 'The topic listed below', color: BUBBLE_ON, shape: 'dot' as const }] : []),
      ]}
      {...DARK_FRAME}
    >
      <ul aria-label="Topics" className="m-0 my-3 flex list-none flex-wrap items-end justify-center gap-x-2 gap-y-4 p-0">
        {themes.map((t) => {
          const size = bubbleSize(t.count, most)
          const on = t.theme === picked
          return (
            <li key={t.theme} className="w-[104px]">
              <button type="button" onClick={() => onPick(t.theme)} aria-pressed={on} className="group flex w-full flex-col items-center gap-1.5" data-testid="map-theme">
                <span
                  className={`map-pin-round grid place-items-center rounded-full text-lg font-bold group-hover:outline group-hover:outline-2 group-hover:outline-teal-200 ${on ? 'text-stone-900' : 'text-white'}`}
                  style={{ width: size, height: size, borderRadius: 9999, background: on ? BUBBLE_ON : BUBBLE }}
                >
                  {t.count.toLocaleString('en-US')}
                </span>
                <span className={`text-center text-[13px] font-semibold leading-tight ${on ? 'text-amber-300' : 'text-stone-200'}`}>{t.label}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </ChartFrame>
  )
}
