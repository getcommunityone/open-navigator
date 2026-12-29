import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchResearch, type ResearchWork } from '../api/research'

// #4762: the academic research behind the site, for researchers. Linked only from the footer, so it never crowds the
// main site. Every work, author and DOI comes from GET /api/research (checked against Crossref, DataCite, OpenAlex or
// the publisher's page); nothing here is typed in. Decision record: web_docs/docs/development/research-and-partners.md.

export const RESEARCH_TITLE = 'The research behind CommunityOne'

/** Section order and plain headings, one per way we use a work. */
export const USE_SECTIONS: ReadonlyArray<{ kind: 'data' | 'method' | 'cited'; heading: string }> = [
  { kind: 'data', heading: 'Data we load' },
  { kind: 'method', heading: 'Methods we follow' },
  { kind: 'cited', heading: 'Work we cite' },
]

/** A work goes under the first way we use it, in USE_SECTIONS order, so it is listed once. */
export function sectionOf(work: Pick<ResearchWork, 'uses'>): 'data' | 'method' | 'cited' | null {
  const kinds = new Set((work.uses ?? []).map((u) => u.use_kind))
  return USE_SECTIONS.find((s) => kinds.has(s.kind))?.kind ?? null
}

function authorLine(work: ResearchWork): string {
  const people = work.authors ?? []
  const authors = people.filter((a) => a.author_role === 'author').map((a) => a.display_name)
  if (authors.length) return authors.join(', ')
  const founders = people.filter((a) => a.author_role === 'founder').map((a) => a.display_name)
  return founders.length ? `Founded by ${founders.join(' and ')}` : ''
}

function CiteButton({ bibtex }: { bibtex: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      type="button"
      className="rounded border border-slate-300 px-2 py-1 text-sm hover:bg-slate-50"
      onClick={() => {
        void navigator.clipboard?.writeText(bibtex).then(() => setCopied(true))
      }}
      aria-label="Copy the BibTeX citation"
    >
      {copied ? 'Copied' : 'Cite (BibTeX)'}
    </button>
  )
}

export function WorkCard({ work }: { work: ResearchWork }) {
  const meta = [work.year, work.venue].filter(Boolean).join(' · ')
  return (
    <li className="rounded-lg border border-slate-200 p-4" data-testid="research-work">
      <h3 className="text-lg font-semibold text-slate-900">
        <a href={work.url} className="underline" target="_blank" rel="noopener noreferrer">
          {work.title}
        </a>
      </h3>
      {authorLine(work) && <p className="mt-1 text-sm text-slate-700">{authorLine(work)}</p>}
      {meta && <p className="text-sm text-slate-600">{meta}</p>}
      <ul className="mt-2 space-y-1">
        {(work.uses ?? []).map((u) => (
          <li key={u.how_we_use} className="text-base">
            {u.how_we_use}{' '}
            {u.used_on_path && (
              <Link to={u.used_on_path} className="underline">
                See it on the site
              </Link>
            )}
          </li>
        ))}
      </ul>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
        {work.doi && <span className="text-slate-600">DOI {work.doi}</span>}
        {work.license && <span className="text-slate-600">License: {work.license}</span>}
        <CiteButton bibtex={work.bibtex} />
      </div>
    </li>
  )
}

export function ResearchList({ works }: { works: ResearchWork[] }) {
  if (!works.length) {
    return (
      <p className="mt-6" data-testid="research-empty">
        The research list isn't available right now.
      </p>
    )
  }
  return (
    <>
      {USE_SECTIONS.map(({ kind, heading }) => {
        const inSection = works.filter((w) => sectionOf(w) === kind)
        if (!inSection.length) return null
        return (
          <section key={kind} className="mt-8" aria-labelledby={`research-${kind}`}>
            <h2 id={`research-${kind}`} className="text-xl font-semibold text-slate-900">
              {heading}
            </h2>
            <ul className="mt-3 space-y-4">
              {inSection.map((w) => (
                <WorkCard key={w.research_work_id} work={w} />
              ))}
            </ul>
          </section>
        )
      })}
    </>
  )
}

export default function Research() {
  const { data, isLoading, isError } = useQuery({ queryKey: ['research'], queryFn: fetchResearch, staleTime: 3600_000 })
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 text-slate-800">
      <h1 className="text-3xl font-bold text-slate-900">{RESEARCH_TITLE}</h1>
      <p className="mt-4 text-base">
        CommunityOne is built on other people's research. These are the papers, datasets and methods we use or cite,
        what we use each one for, and how to cite it.
      </p>
      {isLoading ? (
        <p className="mt-6">Loading the research list…</p>
      ) : (
        <ResearchList works={isError || !data?.available ? [] : data.works ?? []} />
      )}
      <section className="mt-10 rounded-lg bg-slate-50 p-4" aria-labelledby="work-with-us">
        <h2 id="work-with-us" className="text-xl font-semibold text-slate-900">
          Is your work here?
        </h2>
        <p className="mt-2">
          We'd like to hear from you: whether we've used your work the way you meant, and whether our meeting data would
          help your research. <Link to="/partners" className="underline">Partner with us</Link>.
        </p>
      </section>
    </div>
  )
}
