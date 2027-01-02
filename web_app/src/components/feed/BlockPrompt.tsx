// Signed in, Home and Reels open on My block (#6103). That needs one choice first, so Home asks for it over the town's decisions.
import { Link } from 'react-router-dom'

export default function BlockPrompt() {
  return (
    <div data-testid="block-prompt" className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-2xl border border-teal-700 bg-teal-50 px-4 py-3">
      <p className="m-0 min-w-0 flex-1 basis-56 text-[15px] text-stone-800">
        <strong className="text-stone-900">Set up My block.</strong> Home and Reels will then open on what is close to your home.
      </p>
      <Link to="/near-home" className="inline-flex min-h-[44px] items-center rounded-full bg-[#0f766e] px-5 font-bold text-white no-underline hover:bg-[#115e59]">
        Choose my block
      </Link>
    </div>
  )
}
