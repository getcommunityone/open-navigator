import { MapPinIcon } from '@heroicons/react/24/outline'

/** Beside the close-up street map: the address or place it is centred on, and the way to take the pin off. An address gets
 *  its own words and nothing about who lives there or what it is worth (#5639). */
export default function PinnedPlaceCard({ label, kind = 'place', onBack }: { label: string; kind?: 'address' | 'place'; onBack: () => void }) {
  return (
    <div className="rounded-lg border border-rose-200 bg-white p-3 shadow-sm">
      <div className="flex items-start gap-2">
        <div className="rounded-full bg-rose-50 p-1.5 text-rose-700">
          <MapPinIcon className="h-4 w-4" aria-hidden />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[13px] font-semibold text-rose-700">{kind === 'address' ? 'Pinned address' : 'Pinned place'}</div>
          <div className="mt-0.5 text-sm font-semibold leading-snug text-slate-900">{label}</div>
        </div>
      </div>
      <button
        type="button"
        onClick={onBack}
        className="mt-3 min-h-11 w-full rounded-md border border-slate-300 bg-white px-3 text-[14px] font-semibold text-slate-700 hover:bg-slate-50"
      >
        Clear pin
      </button>
      {kind === 'address' ? <p className="mt-2 text-[13px] leading-snug text-slate-600">Only you see this pin. We don&rsquo;t keep the address.</p> : null}
    </div>
  )
}
