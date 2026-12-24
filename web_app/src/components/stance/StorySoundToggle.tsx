import { useEffect, useState } from 'react'
import { Volume2, VolumeX } from 'lucide-react'
import { SOUND_EVENT, readSoundSetting, writeSoundSetting } from '../../utils/stanceSound'

/**
 * Sound switch on the story bar (#5158): lets signed-out and signed-in readers turn story cues on or off without
 * opening Settings. Keeps in step with Settings via `SOUND_EVENT` / `writeSoundSetting`.
 */
export default function StorySoundToggle() {
  const [on, setOn] = useState(() => readSoundSetting())

  useEffect(() => {
    const sync = (e: Event) => {
      const detail = (e as CustomEvent<boolean>).detail
      setOn(typeof detail === 'boolean' ? detail : readSoundSetting())
    }
    window.addEventListener(SOUND_EVENT, sync)
    return () => window.removeEventListener(SOUND_EVENT, sync)
  }, [])

  const label = on ? 'Story sound: On' : 'Story sound: Off'

  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      title={label}
      data-testid="story-sound-toggle"
      onClick={() => writeSoundSetting(!on)}
      className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 transition-colors hover:border-slate-400 hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
    >
      {on ? <Volume2 className="h-4 w-4 shrink-0" aria-hidden="true" /> : <VolumeX className="h-4 w-4 shrink-0" aria-hidden="true" />}
      <span className="hidden sm:inline">{on ? 'Sound on' : 'Sound off'}</span>
    </button>
  )
}
