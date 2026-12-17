import { Link } from 'react-router-dom'
import { TextAlertsView, TextConsent, type TextMode } from '../components/settings/TextAlertsPanel'
import { contactMailto, CONTACT_EMAIL } from '../utils/contact'

// #4290: text alerts, explained without an account. Phone carriers review the sign-up before they let us text anyone,
// and they can't sign in. Each picture is the real Settings view, drawn inert, so it can't send anything and can't
// drift from what readers see. No number, code or meeting is shown: none here would be real.

export const TEXT_ALERTS_TITLE = 'Text alerts'

const noop = () => {}

const STEPS: { mode: TextMode; title: string; text: string }[] = [
  { mode: 'off', title: 'Turn on Text alerts', text: 'Sign in and open Settings, then Following. Texts are off until you turn them on.' },
  { mode: 'enter-number', title: 'Enter your number and agree', text: 'Type your US mobile number, read what you are agreeing to, and choose "Agree and text me a code".' },
  { mode: 'enter-code', title: 'Enter the code we text you', text: 'This proves the number is yours. No alert is sent until you do.' },
  { mode: 'on', title: "You're signed up", text: 'The switch now says on. Turn it off here whenever you like.' },
]

/** One step as Settings draws it: a picture, not a form. `inert` keeps it out of reach of mouse, keyboard and screen
 *  readers; the words beside it say the same. React 18 passes the attribute only as a string. */
function StepPicture({ mode }: { mode: TextMode }) {
  return (
    <div {...{ inert: '' }} data-testid={`text-step-${mode}`} className="mt-3 rounded-xl bg-stone-100 p-4 [&>section]:mb-0 [&>section]:bg-white">
      <TextAlertsView
        mode={mode}
        lastDigits={null}
        busy={false}
        error={null}
        idPrefix={`text-step-${mode}`}
        onTurnOn={noop}
        onTurnOff={noop}
        onSendNumber={noop}
        onConfirm={noop}
        onNewCode={noop}
        onCancel={noop}
      />
    </div>
  )
}

export default function TextAlerts() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 text-slate-800">
      <h1 className="text-3xl font-bold text-slate-900">{TEXT_ALERTS_TITLE}</h1>
      <p className="mt-4 text-lg">
        Get a text when a public meeting or hearing is coming up on something you follow, in a place you follow.
      </p>
      <p className="mt-3">
        Each alert names one meeting or hearing and links to the official agenda or notice. You get at most one alert a
        day, between 9 a.m. and 8 p.m. where the place is, plus a code each time you ask for one to confirm your number.
      </p>
      <p className="mt-3">
        Texts come from CommunityOne Navigator, a service of CommunityOne, a 501(c)(3) nonprofit. They are notices from
        public records. We never text to raise money, or to ask you to support or oppose anything.
      </p>
      <p className="mt-3 text-sm text-slate-600">
        Sign-up opens once the phone carriers approve our texts. Until then, Settings doesn&apos;t offer them.
      </p>

      <section className="mt-8" aria-labelledby="sign-up">
        <h2 id="sign-up" className="text-xl font-semibold text-slate-900">
          How to sign up
        </h2>
        <ol className="mt-3 space-y-8">
          {STEPS.map((step, i) => (
            <li key={step.mode}>
              <h3 className="text-base font-semibold text-slate-900">
                {i + 1}. {step.title}
              </h3>
              <p className="mt-1">{step.text}</p>
              <StepPicture mode={step.mode} />
            </li>
          ))}
        </ol>
      </section>

      <section className="mt-8" aria-labelledby="agree">
        <h2 id="agree" className="text-xl font-semibold text-slate-900">
          What you agree to
        </h2>
        <blockquote className="mt-2 border-l-4 border-stone-300 pl-4" data-testid="text-consent-words">
          <TextConsent />
        </blockquote>
      </section>

      <section className="mt-8" aria-labelledby="stop">
        <h2 id="stop" className="text-xl font-semibold text-slate-900">
          How to stop
        </h2>
        <p className="mt-2">
          Reply STOP to any text, or turn Text alerts off in Settings. Either way we delete your number at once. Reply
          HELP for help.
        </p>
        <p className="mt-2">
          We never sell your number, or share it with anyone for marketing. Questions? Email{' '}
          <a href={contactMailto('Text alerts')} className="underline">
            {CONTACT_EMAIL}
          </a>
          .
        </p>
      </section>

      <p className="mt-8">
        <Link to="/settings" className="font-medium text-teal-800 underline">
          Open Settings
        </Link>
      </p>
    </div>
  )
}
