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
  if (count == null || count <= 0) return <>{meetingCountTitleText(count, subject, place)}</>
  return (
    <span data-title-count-line="">
      <span className="text-3xl font-bold leading-none text-stone-900" data-title-count="">
        {count.toLocaleString('en-US')}
      </span>
      {` ${count === 1 ? 'meeting' : 'meetings'} where ${subject} came up${place ? ` · ${place}` : ' nationwide'}`}
    </span>
  )
}
