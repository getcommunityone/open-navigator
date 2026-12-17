import { MapPinIcon } from '@heroicons/react/24/outline'

/** Right-rail panel of the close-up street map: the place it is centred on, and the way back. */
export default function PinnedPlaceCard({ label, onBack }: { label: string; onBack: () => void }) {
  return (
    <div className="rounded-lg border border-rose-200 bg-white p-3 shadow-sm">
      <div className="flex items-start gap-2">
        <div className="rounded-full bg-rose-50 p-1.5 text-rose-700">
          <MapPinIcon className="h-4 w-4" aria-hidden />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[10px] font-semibold text-rose-700">Pinned place</div>
          <div className="mt-0.5 text-sm font-semibold leading-snug text-slate-900">{label}</div>
        </div>
      </div>
      <button
        type="button"
        onClick={onBack}
        className="mt-3 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
      >
        Clear pin
      </button>
    </div>
  )
}
