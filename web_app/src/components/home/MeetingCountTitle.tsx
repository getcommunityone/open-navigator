/**
 * #2592 (owner, 2026-12-08: "The number for meetings should be larger", "when mousing over a state it should include a clear
 * number for that state"): a home topic map's title, led by the scope's meeting count in large type, e.g. "2,493 meetings
 * where data centers came up nationwide" or "89 meetings where data centers came up · Alabama". The count is the map's own
 * (the same number as the panel's Meetings row). With no count, the title keeps today's words.
 */
export function meetingCountTitleText(count: number | null | undefined, subject: string, place: string | null): string {
  if (count == null || count <= 0) return place ? `Meetings where ${subject} came up · ${place}` : `Meetings where ${subject} came up, by state`
  return `${count.toLocaleString('en-US')} ${count === 1 ? 'meeting' : 'meetings'} where ${subject} came up${place ? ` · ${place}` : ' nationwide'}`
}

export default function MeetingCountTitle({ count, subject, place }: { count: number | null | undefined; subject: string; place: string | null }) {
  const full = meetingCountTitleText(count, subject, place)
  // #2706 (owner, 8 Dec 2026): the title grows on hover ("· North Carolina"); a second line pushed the map down under the
  // pointer. It stays one line: the count and the place stay whole, only the middle phrase shortens ("…"), full text in title.
  if (count == null || count <= 0) return <span className="block min-w-0 truncate" title={full}>{full}</span>
  return (
    <span className="flex min-w-0 items-baseline gap-x-1 whitespace-nowrap" data-title-count-line="" title={full}>
      <span className="text-3xl font-bold leading-none text-stone-900 shrink-0" data-title-count="">
        {count.toLocaleString('en-US')}
      </span>
      <span className="min-w-0 truncate" data-title-middle="">{`${count === 1 ? 'meeting' : 'meetings'} where ${subject} came up`}</span>
      <span className="shrink-0" data-title-place="">{place ? `· ${place}` : 'nationwide'}</span>
    </span>
  )
}
