import { useState, type CSSProperties, type ReactNode } from 'react'
import PlaceControl from '../stance/PlaceControl'
import HowCalculated from '../stance/HowCalculated'
import type { StoryScope } from '../../utils/dataStory'
import type { Caption } from '../../utils/storyCaption'
import { scopePlaceName, splitCaptionAtPlace, splitTextAtPlace, type CaptionPlaceSplit } from '../../utils/captionPlace'
import '../../styles/folio.css'
import '../../styles/stance.css'
import '../../styles/home-place.css'

interface Props {
  /** The caption from `pickCaption` for the page's scope; its words are drawn unchanged. */
  caption: Caption
  /** The topic blank's text ("data centers"). */
  topic: string
  scope: StoryScope
  /** A place picked in the title's control: a state (and city), or null/null for the United States. */
  onPlaceApply?: (stateCode: string | null, city: string | null) => void
  /** The topic word as a dropdown of every live story (#1350); without it the topic is plain text. */
  topicControl?: TopicControl
  /** Optional attributes for the visible controls container (`#home-story-dc`, styling, loading state). */
  id?: string
  className?: string
  ariaBusy?: boolean
  style?: CSSProperties
}

export interface TopicControl {
  /** The current story's slug. */
  value: string
  options: { value: string; label: string; group?: string }[]
  onPick: (slug: string) => void
}

/**
 * The topic word in a title as the stories' inline dropdown (#1350): the same dotted underline and caret as the place
 * blank, a native select so it is keyboard and screen-reader operable. Sized to the word shown where the browser can.
 */
export function TopicSelect({ word, control, tail = '', after }: { word: string; control: TopicControl; tail?: string; /** #2832: the title's ⓘ when the title ends on the topic, drawn on the topic's last line. */ after?: ReactNode }) {
  const cut = word.lastIndexOf(' ')
  const head = cut >= 0 ? word.slice(0, cut + 1) : ''
  const last = cut >= 0 ? word.slice(cut + 1) : word
  // A native select cannot wrap (#1825): a long topic ran past the title's column, under the map. The word is text that
  // wraps; the select lies over it, unseen, so a click, the keyboard and screen readers still use the real control.
  return (
    <span className="home-place home-topic-blank">
      <span className="home-topic-word">
        <span aria-hidden="true">{head}</span>
        {/* The caret stays on the line of the topic's last word (#1826): alone, it wrapped onto a line of its own. */}
        <span className="home-topic-last">
          <span aria-hidden="true">
            {last}
            <span className="stance-blank-caret">▾</span>
            {/* The title's closing punctuation rides on the last word: alone, it wrapped onto a line under a long topic. */}
            {tail && <span className="home-topic-tail">{tail}</span>}
          </span>
          {/* #2832: the ⓘ rides on the last word too (this span doesn't wrap): outside the topic's box, a wrapped topic took
              the whole line and pushed the ⓘ onto a line by itself. Not aria-hidden, and above the unseen select. */}
          {after}
        </span>
      </span>
      <select className="home-topic-select" aria-label="Topic" value={control.value} onChange={(e) => control.onPick(e.target.value)}>
        {[...new Set(control.options.map((o) => o.group))].map((g) => {
          const opts = control.options
            .filter((o) => o.group === g)
            .map((o) => (
              <option key={o.value} value={o.value}>
                {o.value === control.value ? word : o.label}
              </option>
            ))
          return g ? (
            <optgroup key={g} label={g}>
              {opts}
            </optgroup>
          ) : (
            opts
          )
        })}
      </select>
    </span>
  )
}

type Used = { done: boolean; info?: ReactNode }

/**
 * #2832: the title's last word and the ⓘ in one span that doesn't wrap, so the ⓘ never sits on a line by itself (a word
 * joiner alone doesn't stop the browser breaking before an inline-block).
 */
function glueInfo(text: string, info: ReactNode | undefined): ReactNode {
  if (!info) return text
  const m = /(\S+)(\s*)$/.exec(text)
  if (!m) return <>{text}{info}</>
  return (
    <>
      {text.slice(0, m.index)}
      <span className="home-place-nowrap">
        {m[1]}
        {info}
      </span>
      {m[2]}
    </>
  )
}

/**
 * Text with its first mention of the topic word replaced by the topic dropdown (the rest stays text). `atEnd`: this text
 * ends the title, so it carries the ⓘ (`used.info`) on its last word.
 */
function withTopic(text: string, topic: string, control: TopicControl | undefined, used: Used, atEnd = false): ReactNode {
  const info = atEnd ? used.info : undefined
  if (!control || used.done || !topic) return glueInfo(text, info)
  const i = text.toLowerCase().indexOf(topic.toLowerCase())
  if (i < 0) return glueInfo(text, info)
  used.done = true
  const rest = text.slice(i + topic.length)
  // Punctuation right after the topic (the title's "." or ",") goes inside the control, on the last word's line.
  const tail = /^[.,;:!?]+/.exec(rest)?.[0] ?? ''
  const after = rest.slice(tail.length)
  const endsOnTopic = !after.trim()
  return (
    <>
      {text.slice(0, i)}
      <TopicSelect word={text.slice(i, i + topic.length)} control={control} tail={tail} after={endsOnTopic ? info : undefined} />
      {endsOnTopic ? after : glueInfo(after, info)}
    </>
  )
}

/**
 * The home story title (#1206) with the place in scope as a subtle inline place control ("[America ▾] hates data
 * centers."), the same dialog the story pages use (`PlaceControl`: place search, The United States, All of [state], Use
 * my location, a state list; a bottom sheet on a phone). The words come from the shared caption; this only swaps the
 * place for the control. Without `onPlaceApply` the title is plain text.
 */
export default function HomeStoryTitle(props: Props) {
  // The heading is the plain sentence (visually hidden); the interactive controls sit in a sibling div, matching
  // components/stance/SentenceHeading (#2206) so dropdown options, carets, hints, and the ⓘ never pollute the heading (#4773, #5166).
  // It is an h2: home's one h1 is the hero above it (#5138).
  // #2832: the ⓘ rides on the title's last word (or the topic's or place's control, when the title ends on one).
  return (
    <>
      <h2 className="sr-only">{fill(props.caption, props.topic)}</h2>
      <div id={props.id} className={props.className} aria-busy={props.ariaBusy} style={props.style} data-sentence-controls="">
        <HomeStoryTitleText {...props} info={<HowCalculated caption={props.caption} />} />
      </div>
    </>
  )
}

function HomeStoryTitleText({ caption, topic, scope, onPlaceApply, topicControl, info }: Props & { info?: ReactNode }) {
  const split = splitCaptionAtPlace(caption, topic, scope)
  // The title names a broader place than the scope (#1222): it stays plain; `HomeStorySubhead` carries the control.
  if (!split) return <>{withTopic(fill(caption, topic), topic, topicControl, { done: false, info }, true)}</>
  if (!onPlaceApply) return <>{withTopic(`${split.before}${split.place}${split.after}`, topic, topicControl, { done: false, info }, true)}</>
  return <PlaceSplit split={split} scope={scope} onPlaceApply={onPlaceApply} topic={topic} topicControl={topicControl} info={info} />
}

const fill = (caption: Caption, topic: string) =>
  caption.template
    .map((p) => (typeof p === 'string' ? p : p.blank === 'place' ? caption.place : topic))
    .join('')
    .replace(/\s+/g, ' ')
    .trim()

function PlaceSplit({
  split,
  scope,
  onPlaceApply,
  topic = '',
  topicControl,
  info,
}: {
  split: CaptionPlaceSplit
  scope: StoryScope
  onPlaceApply: NonNullable<Props['onPlaceApply']>
  topic?: string
  topicControl?: TopicControl
  info?: ReactNode
}) {
  const used: Used = { done: false, info }
  const [open, setOpen] = useState(false)
  const { before, place, after } = split
  // Closing punctuation stays on the control's line, so "." never wraps alone.
  const mark = /^[.?!,;:]/.exec(after)?.[0] ?? ''
  const rest = after.slice(mark.length)
  // #2832: a title that ends on the place carries the ⓘ in the place's no-wrap span.
  const endsOnPlace = !rest.trim()
  return (
    <>
      {withTopic(before, topic, topicControl, used)}
      <span className="home-place-nowrap">
        <PlaceControl
          variant="blank"
          themeClassName="home-place"
          display={place}
          stateCode={scope.stateCode ?? undefined}
          city={scope.city ?? null}
          open={open}
          onOpenChange={setOpen}
          onApply={onPlaceApply}
        />
        {mark}
        {endsOnPlace && info}
      </span>
      {endsOnPlace ? rest : withTopic(rest, topic, topicControl, used, true)}
    </>
  )
}

interface SubheadProps extends Props {
  /** The line under the title (or null). */
  subhead: string | null
  className?: string
}

/**
 * The line under the home title (#1222). When the title names a broader place than the scope ("America hates data
 * centers." at Tuscaloosa), the scope's place control moves here: on the place where the line names it, else as a
 * "Showing [Tuscaloosa, Alabama ▾]" lead. Otherwise the line is plain text.
 */
export function HomeStorySubhead({ caption, topic, scope, onPlaceApply, subhead, className = 'home-story-subhead' }: SubheadProps) {
  const titleHasPlace = splitCaptionAtPlace(caption, topic, scope) != null
  if (titleHasPlace || !onPlaceApply) return subhead ? <p className={className}>{subhead}</p> : null
  const name = scopePlaceName(scope)
  const split = splitTextAtPlace(subhead, name) ?? { before: 'Showing ', place: name, after: subhead ? `. ${subhead}` : '.' }
  return (
    // A div, not a p: the place control's dialog is a div.
    <div className={className} data-testid="home-story-scope-line">
      <PlaceSplit split={split} scope={scope} onPlaceApply={onPlaceApply} />
    </div>
  )
}
