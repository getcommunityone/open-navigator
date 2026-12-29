import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { docsUrl } from '../../utils/docsLinks'

// The How it works guides (#4239). Every sentence here is something the site does today or a rule already written down
// (AGENTS.md, CLAUDE.md, web_docs/docs/development). No counts: they change, and the pages that show them count live.

export interface Guide {
  slug: string
  title: string
  /** One line under the title, on the list and at the top of the guide. */
  summary: string
  sections: { heading: string; body: ReactNode }[]
  /** The one thing to do next. */
  action: { label: string; to: string }
}

export interface GuideGroup {
  title: string
  slugs: string[]
}

const a = 'font-medium text-teal-800 underline'
const list = 'list-disc space-y-1.5 pl-6'
const steps = 'list-decimal space-y-1.5 pl-6'

function DocLink({ path, children }: { path: string; children: ReactNode }) {
  return (
    <a href={docsUrl(path)} target="_blank" rel="noopener noreferrer" className={a}>
      {children}
    </a>
  )
}

export const GUIDES: Guide[] = [
  {
    slug: 'data-stories',
    title: 'How to use Data stories',
    summary: 'See what people said for and against an issue, place by place, then go to the meeting itself.',
    sections: [
      {
        heading: 'Start with the headline',
        body: (
          <p>
            A data story is about one issue, such as data centers or short-term rentals. Its headline changes with the
            place you choose: the nation, a state or a city. Pick the topic and the place in the headline.
          </p>
        ),
      },
      {
        heading: 'Read the map',
        body: (
          <ul className={list}>
            <li>The key beside the map names every colour drawn, in words.</li>
            <li>Choose one question, or all of a topic's questions.</li>
            <li>
              Use <strong>Compare</strong> to switch between what the public said and how officials voted.
            </li>
            <li>A plain area means we have nothing to show there yet. It doesn't mean nobody spoke.</li>
          </ul>
        ),
      },
      {
        heading: 'Check it yourself',
        body: (
          <p>
            Quotes link to the meeting they came from, and the ⓘ beside a claim says how we counted.
          </p>
        ),
      },
      {
        heading: 'Do something about it',
        body: (
          <p>
            The last screens list what's coming up and what you can do: add a meeting to your calendar, contact an
            official, or follow the topic.
          </p>
        ),
      },
    ],
    action: { label: 'Open the data stories', to: '/stories' },
  },
  {
    slug: 'your-town',
    title: 'How to use My Town',
    summary: 'One place for a town’s meetings, government, money and help, with a weekly newsletter.',
    sections: [
      {
        heading: 'Find your place',
        body: (
          <p>
            Search by city, county or ZIP code, or use your location. We don't need your street address. Looking doesn't keep a
            town: press Make this my town on its page and My Town opens it next time. With two or more towns the menu says My Towns, and each town’s page has a row to move between them.
          </p>
        ),
      },
      {
        heading: 'What’s on a town’s pages',
        body: (
          <ul className={list}>
            <li>
              <strong>Front Page:</strong> the latest decisions, what's coming up and the newest meetings.
            </li>
            <li>
              <strong>Government:</strong> who governs the place, its officials and its local laws.
            </li>
            <li>
              <strong>Meetings:</strong> the latest meetings, the disputed decisions, and agendas and minutes by year.
            </li>
            <li>
              <strong>Community:</strong> shelter, food and health care nearby.
            </li>
            <li>
              <strong>Where your taxes go:</strong> what you pay in local taxes and who gets it, where we have the figures.
            </li>
          </ul>
        ),
      },
      {
        heading: 'If a section is missing',
        body: <p>We show a section only when we have records for that place. We'd rather leave it out than show an empty page.</p>,
      },
      {
        heading: 'Keep up with it',
        body: (
          <p>
            Follow a town to get Our Town Weekly by email on Mondays. You need an account to follow. Every email has a
            link that stops it without signing in.
          </p>
        ),
      },
    ],
    action: { label: 'Open your town', to: '/your-town' },
  },
  {
    slug: 'search',
    title: 'How to search public records',
    summary: 'Find a meeting, a decision, a bill, a nonprofit or an official in one search box.',
    sections: [
      {
        heading: 'Type it the way you’d say it',
        body: (
          <p>
            Put the place in your search if you like, such as “budget Tuscaloosa”. We read the place and search there.
          </p>
        ),
      },
      {
        heading: 'Narrow it down',
        body: (
          <ul className={list}>
            <li>Choose the kinds of result you want: meetings, documents, decisions, bills, organizations and more.</li>
            <li>Choose a state, then a city, then a board or council.</li>
            <li>Sort by relevance, or by the newest or oldest.</li>
          </ul>
        ),
      },
      {
        heading: 'See why a result matched',
        body: (
          <p>
            When the match is inside a document or a transcript, we show the passage with your words marked, so you can
            judge it before you open it.
          </p>
        ),
      },
      {
        heading: 'Nothing found?',
        body: (
          <p>
            Try fewer words or a wider place. We don't hold every meeting of every government: see{' '}
            <Link to="/how-it-works/coverage" className={a}>
              what we cover and what we don't
            </Link>
            .
          </p>
        ),
      },
    ],
    action: { label: 'Search the records', to: '/search' },
  },
  {
    slug: 'sources',
    title: 'Where our information comes from',
    summary: 'Public records: meetings, documents, bills, budgets and nonprofit filings.',
    sections: [
      {
        heading: 'Meetings',
        body: (
          <p>
            We read the recordings, captions, agendas and minutes that governments publish on their own websites, their
            video channels and the services that host their meetings. We also use public research collections of meeting
            transcripts.
          </p>
        ),
      },
      {
        heading: 'Everything else',
        body: (
          <ul className={list}>
            <li>State bills, from Open States.</li>
            <li>People and places, from the U.S. Census Bureau.</li>
            <li>Nonprofits, from the tax returns they file with the IRS.</li>
            <li>Places on the maps, from public agencies and open community lists, each named where it's shown.</li>
          </ul>
        ),
      },
      {
        heading: 'How we collect it',
        body: (
          <p>
            Our collector says who it is, goes slowly, and reads public pages only. It never gets around a paywall or a
            bot check.
          </p>
        ),
      },
      {
        heading: 'The full list',
        body: (
          <p>
            <DocLink path="/data-sources/citations">Data and citations</DocLink> names our sources and their licenses.
          </p>
        ),
      },
    ],
    action: { label: 'Search the records', to: '/search' },
  },
  {
    slug: 'counting',
    title: 'How we count and classify decisions',
    summary: 'What “for” and “against” mean, when we call a place divided, and when we say nothing.',
    sections: [
      {
        heading: 'For and against',
        body: (
          <p>
            Each question has two sides, named in plain words. We put a speaker on a side only when their own words take
            one. A speaker who only asks a question, or whose side isn't clear, isn't counted for or against.
          </p>
        ),
      },
      {
        heading: 'Divided',
        body: (
          <p>
            We call a place divided when at least 5 residents took a side and at least 30% of them were on the smaller
            side. One person disagreeing with fourteen others isn't a divided town.
          </p>
        ),
      },
      {
        heading: 'Rising and falling',
        body: (
          <p>
            We collect more meetings every month, so a bigger count can just mean we collected more. When we say a topic
            is rising or falling, or compare two places, we compare the share of recorded meetings where it came up. We
            do that only with at least 20 recorded meetings in each place and period. Below that, we say it can't be
            compared.
          </p>
        ),
      },
      {
        heading: 'What people said isn’t a poll',
        body: (
          <p>
            People who speak at a meeting chose to be there. Their words show what was said in that room, not what the
            whole town thinks.
          </p>
        ),
      },
    ],
    action: { label: 'See the decisions on a map', to: '/decisions-map' },
  },
  {
    slug: 'ai',
    title: 'How we use AI',
    summary: 'AI reads the long meetings. Decisions and quotes link back to the record, so you can check them.',
    sections: [
      {
        heading: 'What AI does here',
        body: (
          <ul className={list}>
            <li>Turns meeting video into a written transcript, where there isn't one.</li>
            <li>Finds the decisions, votes, dollar amounts and quotes in a meeting.</li>
            <li>Sorts what people said by topic, question and side.</li>
            <li>Writes short summaries.</li>
          </ul>
        ),
      },
      {
        heading: 'What we don’t let it do',
        body: (
          <ul className={list}>
            <li>Make up a number. If we don't have a figure, we say so.</li>
            <li>Guess at a resident's health, religion, ethnicity, immigration status or motives.</li>
            <li>Write a quote. Quotes come from the meeting's own transcript, with a link to the recording.</li>
          </ul>
        ),
      },
      {
        heading: 'It can be wrong',
        body: (
          <p>
            AI mishears names, misses votes and sometimes puts words with the wrong speaker. Treat a summary as a guide to
            the meeting, not as the official record. The government's own minutes and recording are the record.
          </p>
        ),
      },
    ],
    action: { label: 'Tell us what we got wrong', to: '/corrections' },
  },
  {
    slug: 'editorial-standards',
    title: 'Editorial standards',
    summary: 'The rules we hold ourselves to when we say something about a place or a person.',
    sections: [
      {
        heading: 'Show the proof',
        body: (
          <ul className={list}>
            <li>Every headline, rank and comparison has to follow from records we hold.</li>
            <li>If we can't prove it, we don't say it.</li>
            <li>We never show made-up or sample numbers.</li>
          </ul>
        ),
      },
      {
        heading: 'Show both sides',
        body: (
          <p>
            Where people spoke for and against, we show both, in their own words. We don't tell you which side is right.
          </p>
        ),
      },
      {
        heading: 'Respect people',
        body: (
          <ul className={list}>
            <li>Officials are named in full for what they do in office.</li>
            <li>Residents who speak are shown by first name and last initial.</li>
            <li>We don't name children or students.</li>
            <li>We don't look up private people or attach health, religion or other sensitive details to them.</li>
          </ul>
        ),
      },
      {
        heading: 'Local news',
        body: (
          <p>
            We show the headline and a link to the newsroom that reported the story. We don't present their reporting as
            ours.
          </p>
        ),
      },
      {
        heading: 'Fix mistakes',
        body: (
          <p>
            Anyone shown here can ask us to correct, hide or remove how we show them, and a person reviews every request.
          </p>
        ),
      },
    ],
    action: { label: 'Ask for a correction', to: '/corrections' },
  },
  {
    slug: 'coverage',
    title: 'What we cover and what we don’t',
    summary: 'We don’t have every meeting. Here is what’s missing and how to read a gap.',
    sections: [
      {
        heading: 'Not every government, not every meeting',
        body: (
          <p>
            Many small governments don't record their meetings or put them online. For others we have some years and not
            others. We add more all the time.
          </p>
        ),
      },
      {
        heading: 'We list more than we’ve read',
        body: (
          <p>
            We know about many meetings whose recording hasn't been read yet. Those meetings have a page and a link to
            the recording, but no summary, votes or quotes.
          </p>
        ),
      },
      {
        heading: 'How to read a gap',
        body: (
          <ul className={list}>
            <li>A blank place on a map means we have nothing to show, not that nothing happened.</li>
            <li>“No data available” means we looked and don't hold it.</li>
            <li>A vote missing from a summary may still be in the official minutes.</li>
          </ul>
        ),
      },
    ],
    action: { label: 'Find a place we cover', to: '/jurisdictions' },
  },
  {
    slug: 'questions',
    title: 'Frequently asked questions',
    summary: 'Is it free, do I need an account, and why is my town missing something?',
    sections: [
      {
        heading: 'Is it free?',
        body: <p>Yes. CommunityOne is a 501(c)(3) nonprofit, and the code is open source.</p>,
      },
      {
        heading: 'Are you part of the government?',
        body: <p>No. We're independent. We read the records that governments publish.</p>,
      },
      {
        heading: 'Do I need an account?',
        body: <p>No, not to read or search. You need one to follow a town or a topic and get the newsletter and alerts.</p>,
      },
      {
        heading: 'Why is my town missing something?',
        body: (
          <p>
            Most often because the records aren't online or we haven't read them yet. See{' '}
            <Link to="/how-it-works/coverage" className={a}>
              what we cover and what we don't
            </Link>
            .
          </p>
        ),
      },
      {
        heading: 'I spoke at a meeting. Can you take my name off?',
        body: (
          <p>
            Yes. Choose <strong>Is this you?</strong> under the quote, or see{' '}
            <Link to="/corrections" className={a}>
              Corrections and removals
            </Link>
            . You don't need to prove anything to have your name hidden.
          </p>
        ),
      },
      {
        heading: 'How do I stop the emails?',
        body: (
          <ol className={steps}>
            <li>Choose the unsubscribe link at the bottom of any email. You don't need to sign in.</li>
            <li>
              Or turn them off in{' '}
              <Link to="/settings" className={a}>
                Settings
              </Link>
              .
            </li>
          </ol>
        ),
      },
    ],
    action: { label: 'Ask us something else', to: '/chat' },
  },
]

export const GUIDE_GROUPS: GuideGroup[] = [
  { title: 'Using the site', slugs: ['data-stories', 'your-town', 'search'] },
  { title: 'How we know', slugs: ['sources', 'counting', 'ai'] },
  { title: 'Standards and answers', slugs: ['editorial-standards', 'coverage', 'questions'] },
]

export function guideBySlug(slug: string | undefined): Guide | undefined {
  return GUIDES.find((g) => g.slug === slug)
}
