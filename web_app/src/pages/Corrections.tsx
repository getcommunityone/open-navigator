import { Link } from 'react-router-dom'
import { CONTACT_EMAIL, contactMailto } from '../utils/contact'

// #1064: how anyone shown on the site asks us to correct, hide or remove how we show them (AGENTS.md, "Correction and
// removal"). Every step named here exists on the site today; nothing is promised that isn't built.

export const CORRECTIONS_TITLE = 'Corrections and removals'

export default function Corrections() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 text-slate-800">
      <h1 className="text-3xl font-bold text-slate-900">{CORRECTIONS_TITLE}</h1>
      <p className="mt-4 text-base">
        Anyone shown on CommunityOne can ask us to correct, hide or remove how we show them. Here is how.
      </p>
      <p className="mt-3 text-base" data-testid="corrections-no-sign-in">
        To hide your name or remove a quote, you don't need to sign in or prove anything: email{' '}
        <a href={contactMailto('Hide my name or remove a quote')} className="underline">
          {CONTACT_EMAIL}
        </a>{' '}
        with the page link, or use <strong>Is this you?</strong> under the quote.
      </p>

      <section className="mt-8" aria-labelledby="spoke">
        <h2 id="spoke" className="text-xl font-semibold text-slate-900">
          If you spoke at a public meeting
        </h2>
        <p className="mt-2">
          We quote what residents said at public meetings, from the public recording. We show a resident's name as a
          first name and last initial, and we never look up anything else about you.
        </p>
        <ol className="mt-3 list-decimal space-y-1 pl-6">
          <li>
            Find your quote and choose <strong>Is this you?</strong> under it.
          </li>
          <li>To show or correct your name, sign in, so that only you can change how you're shown.</li>
          <li>
            Choose what you'd like: show your full name or organization, correct who said it, hide your name (the quote
            stays, shown as "A resident"), remove the quote (the link to the public recording stays), or send us
            feedback.
          </li>
        </ol>
        <p className="mt-3">
          To show or correct a name, tell us you spoke at that meeting and the gist of what you said, so we can check it
          against the recording. To hide your name or remove a quote, you don't need to prove anything.
        </p>
      </section>

      <section className="mt-8" aria-labelledby="review">
        <h2 id="review" className="text-xl font-semibold text-slate-900">
          What happens next
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-6">
          <li>A person reviews every request by hand. Nothing changes on the site until it is approved.</li>
          <li>Once a hide or remove is approved, it shows the next time the page loads.</li>
          <li>We keep only what you write in the request, and you can delete your request.</li>
          <li>We never email, text or call you unless you ask us to.</li>
        </ul>
      </section>

      <section className="mt-8" aria-labelledby="officials">
        <h2 id="officials" className="text-xl font-semibold text-slate-900">
          If you are a public official
        </h2>
        <p className="mt-2">
          On your page, choose <strong>Is this you?</strong> and sign in with the email address listed on your
          government's own website. Once it matches, you can correct your title, biography and photo.
        </p>
      </section>

      <section className="mt-8" aria-labelledby="other">
        <h2 id="other" className="text-xl font-semibold text-slate-900">
          Anything else
        </h2>
        <p className="mt-2">
          To ask about a community page, a quote you can't find, or anything we show about you, email{' '}
          <a href={contactMailto('Correction or removal request')} className="underline">
            {CONTACT_EMAIL}
          </a>{' '}
          or use <Link to="/chat" className="underline">Chat &amp; Contact</Link>. If showing something puts you at risk,
          say so: we honour a removal request even without full proof when the risk is plausible.
        </p>
      </section>
    </div>
  )
}
