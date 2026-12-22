import { NEUTRAL_LINE } from '../utils/neutralLine'

/** Visible neutrality line required on pages about legislation, ballot measures, candidates, worship or giving (#4310, #4881). */
export default function NeutralLineNote({ className = 'mt-2 text-sm text-gray-600' }: { className?: string }) {
  return (
    <p className={className} data-neutral-line="">
      {NEUTRAL_LINE}
    </p>
  )
}
