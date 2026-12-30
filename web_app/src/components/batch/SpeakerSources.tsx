import type { SpeakerSource } from '../../api/batchJobs'
import { speakerSourceNote } from './stageReporting'

const count = (n: number) => n.toLocaleString('en-US')

/** The speaker step's own steps (#5706): one line per place the labels come from. Counts only, never a name. */
export default function SpeakerSources({ sources, nowMs }: { sources: SpeakerSource[]; nowMs?: number }) {
  if (!sources.length) return null
  return (
    <ul className="mt-1.5 space-y-1 text-[11px] text-slate-600" data-testid="speaker-sources">
      {sources.map((s) => {
        const note = speakerSourceNote(s, nowMs)
        return (
          <li key={s.key} data-testid={`speaker-source-${s.key}`}>
            <span className="font-medium text-slate-700">{s.label}</span>{' '}
            <span className="tabular-nums">
              {count(s.done)} of {count(s.total)}
            </span>
            {s.added_24h ? <span className="tabular-nums text-teal-800"> · +{count(s.added_24h)} in 24h</span> : null}
            <span className={`block ${note.late ? 'text-amber-800' : 'text-slate-500'}`}>{note.text}</span>
          </li>
        )
      })}
    </ul>
  )
}
