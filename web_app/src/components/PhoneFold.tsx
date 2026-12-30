// A section of a long page that starts folded on a phone, with its name showing, and is always open on a wider screen (#5595).
import { useId, useState, type ReactNode } from 'react'
import { ChevronDown } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function PhoneFold({ title, link, testId, children }: {
  title: string
  /** Where the section leads: beside its name on a wide screen, under what it holds on a phone. */
  link?: { to: string; label: string }
  testId?: string
  children: ReactNode
}) {
  const [open, setOpen] = useState(false)
  const id = useId()
  const anchor = (className: string) =>
    link && <Link to={link.to} className={`min-h-[44px] items-center font-semibold text-teal-800 hover:underline ${className}`}>{link.label} →</Link>
  return (
    <section aria-labelledby={`${id}-h`} data-testid={testId} className="mt-10 border-t-2 border-gray-900 pt-5 max-sm:mt-0 max-sm:border-t max-sm:border-gray-300 max-sm:pt-0">
      <div className="flex flex-wrap items-center justify-between gap-x-4">
        <h2 id={`${id}-h`} className="m-0 text-xl font-bold text-gray-900 max-sm:w-full">
          <span className="max-sm:hidden">{title}</span>
          <button type="button" aria-expanded={open} aria-controls={`${id}-c`} onClick={() => setOpen((o) => !o)} className="flex min-h-[56px] w-full items-center justify-between gap-3 text-left font-[inherit] sm:hidden">
            {title}
            <ChevronDown aria-hidden="true" size={20} className={`flex-none text-gray-600 transition-transform motion-reduce:transition-none ${open ? 'rotate-180' : ''}`} />
          </button>
        </h2>
        {anchor('hidden sm:inline-flex')}
      </div>
      <div id={`${id}-c`} className={open ? 'max-sm:pb-6' : 'max-sm:hidden'}>
        {children}
        {anchor('mt-2 inline-flex sm:hidden')}
      </div>
    </section>
  )
}
