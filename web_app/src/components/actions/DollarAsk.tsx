import { useEffect, useState } from 'react'
import { useSavedState } from '../../contexts/LocationContext'
import { track } from '../../lib/analytics'
import { mayAsk } from '../../utils/givingStates'
import './MeetingActions.css'

/** CommunityOne's own donation form on Zeffy (owner, 2026-12-16, #4224). It opens with $1 filled in. */
export const ZEFFY_FORM_URL = 'https://www.zeffy.com/en-US/donation-form/your-town-is-deciding-are-you-in-the-room'
/**
 * CommunityOne's PayPal Giving Fund page, for readers who prefer PayPal (owner, 2026-12-18, #4622). The gift goes to PayPal
 * Giving Fund, which passes it to us; our PayPal webhook doesn't see it. Its page decides the amount and how often.
 */
export const PAYPAL_DONATE_URL = 'https://www.paypal.com/us/fundraiser/charity/5964215'

const SEEN_KEY = 'give_ask_seen'
/** Until when this device isn't asked again, in milliseconds (#4288). */
const QUIET_KEY = 'give_ask_quiet_until'
const DAY = 24 * 60 * 60 * 1000
/** A "Not now" is kept for 90 days. A reader who went to give isn't asked for a year: we can't see whether they did. */
export const QUIET_DAYS = { no: 90, gave: 365 } as const

type SeenStore = Pick<Storage, 'getItem' | 'setItem'>

function visitStore(): SeenStore | null {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    return null // storage is blocked: the ask may show again, nothing breaks
  }
}

/** Has the ask already been shown on this visit (this browser tab)? */
export function askSeen(store: SeenStore | null = visitStore()): boolean {
  try {
    return store?.getItem(SEEN_KEY) === '1'
  } catch {
    return false
  }
}

export function markAskSeen(store: SeenStore | null = visitStore()): void {
  try {
    store?.setItem(SEEN_KEY, '1')
  } catch {
    // storage is full or blocked
  }
}

function deviceStore(): SeenStore | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage
  } catch {
    return null
  }
}

/** Did this reader say no, or go to give, recently enough that we leave them alone? */
export function askQuiet(now: number = Date.now(), store: SeenStore | null = deviceStore()): boolean {
  try {
    return Number(store?.getItem(QUIET_KEY) ?? 0) > now
  } catch {
    return false
  }
}

export function keepAskQuiet(why: keyof typeof QUIET_DAYS, now: number = Date.now(), store: SeenStore | null = deviceStore()): void {
  try {
    store?.setItem(QUIET_KEY, String(now + QUIET_DAYS[why] * DAY))
  } catch {
    // storage is full or blocked
  }
}

interface Props {
  /** The conversion the reader just completed, e.g. `add_public_hearing`; empty when the ask ends a page instead. */
  action: string
  topic: string
  stateCode: string | null
  /** The question before the ask; a page that ends with it gives its own. */
  lead?: string
}

/**
 * The last step after a reader gets something useful: $1 a year, with the reason, and a way to say no (#4224).
 *
 * At most once per visit, never before the action, and not again for a while after a "Not now" or a press to give (#4288).
 * Only in a state where we may ask (#4339, `givingStates.ts`): the page's state, and the reader's saved town if any.
 * It carries no figure about our costs or what others gave. Zeffy or PayPal takes the payment in its own tab; we never
 * touch card data.
 */
export default function DollarAsk(props: Props) {
  const [open, setOpen] = useState(() => !askSeen() && !askQuiet())
  const savedState = useSavedState()
  const show = open && mayAsk(props.stateCode, savedState)
  useEffect(() => {
    if (show) markAskSeen()
  }, [show])
  return show ? (
    <DollarAskView
      {...props}
      onGive={() => keepAskQuiet('gave')}
      onDismiss={() => {
        keepAskQuiet('no')
        setOpen(false)
      }}
    />
  ) : null
}

export function DollarAskView({ action, topic, stateCode, lead = 'Did this help?', onGive, onDismiss }: Props & { onGive?: () => void; onDismiss: () => void }) {
  const started = () => {
    onGive?.()
    track('donate_start', {
      content_type: action || undefined,
      method: 'communityone',
      topic: topic || undefined,
      state_code: stateCode ?? undefined,
    })
  }
  return (
    <div className="ma-ask" data-testid="dollar-ask">
      <p className="ma-ask-why">
        <strong>{lead}</strong> We&apos;re a small nonprofit. $1 a year helps keep local meetings free and searchable for everyone.
        It repeats every year until you stop it.
      </p>
      <div className="ma-row">
        <a
          className="ma-btn ma-ask-give"
          href={ZEFFY_FORM_URL}
          target="_blank"
          rel="noopener noreferrer"
          data-give="communityone"
          onClick={started}
        >
          Give $1 a year ↗
        </a>
        <a className="ma-btn" href={PAYPAL_DONATE_URL} target="_blank" rel="noopener noreferrer" data-give="paypal" onClick={started}>
          Use PayPal ↗
        </a>
        <button type="button" className="ma-btn" onClick={onDismiss}>
          Not now
        </button>
      </div>
      <p className="ma-note">Zeffy handles card payments. It suggests a small tip for itself, which you can change to $0.</p>
    </div>
  )
}
