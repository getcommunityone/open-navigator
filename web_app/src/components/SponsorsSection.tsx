import { SPONSORS, SPONSOR_TIERS, type Sponsor } from '../data/sponsors'

// #3580: sponsors by tier on /about. A tier with no sponsors is not shown.
export default function SponsorsSection({ sponsors = SPONSORS }: { sponsors?: Sponsor[] }) {
  const tiers = SPONSOR_TIERS.map((t) => ({ ...t, items: sponsors.filter((s) => s.tier === t.tier) })).filter(
    (t) => t.items.length > 0,
  )
  if (tiers.length === 0) return null
  return (
    <section id="sponsors" className="mt-8" aria-labelledby="sponsors-heading">
      <h2 id="sponsors-heading" className="text-xl font-semibold text-slate-900">
        Sponsors and supporters
      </h2>
      <p className="mt-2 text-slate-700">
        These organizations give us their services free or at a discount, so more of our budget goes to local news.
        Thank you.
      </p>
      {tiers.map((t) => (
        <div key={t.tier} className="mt-4" data-testid={`sponsor-tier-${t.tier}`}>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">{t.label}</h3>
          <ul className="mt-2 space-y-2">
            {t.items.map((s) => (
              <li key={s.name}>
                <a
                  href={s.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-medium text-teal-800 underline underline-offset-2"
                >
                  {s.name}
                </a>
                <span className="text-slate-700">: {s.gives}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}
