import { Link } from 'react-router-dom'

/** One of home's three doors (#4138): the button that opens a section's own page. One per section, same look each time. */
export default function HomeDoor({ to, label }: { to: string; label: string }) {
  return (
    <Link
      to={to}
      data-testid="home-door"
      className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-teal-700 bg-white px-5 py-2.5 text-[15px] font-bold text-teal-800 no-underline hover:bg-teal-50"
    >
      {label} <span aria-hidden="true">→</span>
    </Link>
  )
}
