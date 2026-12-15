---
title: Frame analysis in everyday words
description: How we group what people say for and against a local issue into a few common reasons and frames, name each frame in plain words, place each speaker's comment in it, and show it on the Data Stories without long, hard-to-read quotes.
---

# Frame analysis in everyday words

Issue: [#3583](https://github.com/getcommunityone/open-navigator/issues/3583). Related design: the side-reasons
classifier (curated reason list per question, `data/cache/side_reasons_design_20261214.md`), the frame seed
`dbt_project/seeds/policy_frame.csv` and `public.canonical_argument`.

## The problem

A Data Story shows where a community argued for or against something. Today it shows that with quotes, and quotes are
hard to read: people ramble, repeat themselves and often never say why. Ten people can make the same point in ten
different ways, and a reader has to read all ten to notice.

Frame analysis fixes this. It sorts what people said into a few common reasons, so the reader sees "8 people worried
about the cost to taxpayers" instead of eight long quotes.

## What a frame is

A **frame** is the angle someone takes on an issue. Two people can both oppose a data center: one because of the
water bill, the other because of noise at night. Same side, different frames.

Researchers have a standard list of 15 frames for policy debates (the Policy Frames Codebook, Boydstun and others).
We already use it: it is `policy_frame.csv`, and every canonical argument carries a `frame_id`. The list works across
every topic and every state, which is what lets us compare. Its names are written for researchers ("capacity and
resources", "external regulation and reputation"), so we never show them as the headline.

## Three layers, from plain to precise

| Layer | What it is | Example | Where the reader sees it |
| --- | --- | --- | --- |
| **Reason** | A short, plain sentence that one question's speakers actually gave, written for that question (6 words or fewer, neutral) | "Records everyone, not just suspects" | The headline list: "Why people were against" |
| **Everyday frame** | The plain-words name of the frame a reason belongs to | "Privacy and our rights" | A small tag on each reason, and the roll-up across topics |
| **Research frame** | The codebook frame | `legality_constitutionality_jurisprudence` | Behind the ⓘ, with the method |

Below the reason sits the speaker's own words: one short quote per reason, with the speaker shown as "First L." and a
Watch video button that starts at that moment.

## The 15 frames in everyday words

The proposed everyday names. They would go into `policy_frame.csv` as a new `everyday_label` column in the PR that
builds the reasons (not this one).

| Research frame (`frame_id`) | Everyday name | The question a neighbour would ask |
| --- | --- | --- |
| `economic` | Money and taxes | What will it cost us, and who pays? |
| `capacity_and_resources` | Can we handle it? | Do we have the staff, water, roads or power for this? |
| `morality` | Right and wrong | Is this the right thing to do? |
| `fairness_and_equality` | Fair to everyone? | Does it treat some people or neighbourhoods worse? |
| `legality_constitutionality_jurisprudence` | Privacy, rights and the law | Is it legal, and does it respect our rights? |
| `policy_prescription_and_evaluation` | Does the plan work? | Will this actually fix the problem? |
| `crime_and_punishment` | Crime and policing | Will it stop crime, or punish the wrong people? |
| `security_and_defense` | Keeping us safe | Does it protect us from a threat? |
| `health_and_safety` | Health and safety | Is it a danger to our health or safety? |
| `quality_of_life` | Daily life and the neighbourhood | Noise, traffic, property values, the feel of the place |
| `cultural_identity` | Our history and way of life | Does it fit who we are as a town? |
| `public_opinion` | What neighbours want | Do most people here want this? |
| `political` | Politics and process | Was this decided fairly and in the open? |
| `external_regulation_and_reputation` | What others require of us | The state says so; what will other towns think? |
| `other` | Something else | A clear reason that fits none of the above |

## How a comment is placed

1. **Speaker turns, not snippets.** We read everything one speaker said in the meeting, not a 10-word quote. About
   half of short quotes give no reason; most whole speeches do.
2. **Side first.** The meeting read (Pass 2) already says whether the speaker was for or against. The reason step
   never changes the side.
3. **Pick from the list.** A cheap text model (Haiku, text only, no audio) picks at most two reasons for the speaker
   from that question's list for that side. It can also answer "gave no reason" or "off topic". It may not invent a
   reason: a slug that isn't on the list is rejected.
4. **Prove it.** The model returns the words that give the reason. If those words are not in the speaker's turns
   exactly as said, the tag is dropped.
5. **Roll up.** Each reason belongs to one family (`reason_family`), and each family points to one frame
   (`policy_frame_id`). So a reason always has an everyday frame and a research frame, with no second model call.

```mermaid
flowchart LR
  subgraph Meeting["In the meeting"]
    A["Public meeting<br/>video and transcript"] --> B["One speaker's<br/>full turns"]
  end
  subgraph Read["What we work out"]
    B --> C{"For or against?<br/>(meeting read)"}
    C --> D["Reason, picked from<br/>this question's list<br/>(at most 2)"]
    D --> E["Reason family"]
    E --> F["Research frame<br/>(15-frame codebook)"]
  end
  subgraph Site["What the reader sees"]
    D --> G["Why people were against:<br/>Records everyone, not just suspects<br/>8 people"]
    F --> H["Everyday tag:<br/>Privacy, rights and the law"]
    B --> I["One short quote<br/>from First L.<br/>and Watch video"]
    F -.-> J["Behind the ⓘ: frame name,<br/>method, counts, coverage"]
  end
```

## Grouping people who make the same point

Speakers who give the same reason form one group. The site shows the group, not each person:

> **Why people were against** (in [place], on [question])
> - Records everyone, not just suspects · *Privacy, rights and the law* · N people · one quote · Watch
> - No public vote before buying them · *Politics and process* · N people · one quote · Watch
> - Cost to taxpayers · *Money and taxes* · N people · one quote · Watch
>
> N people against gave no reason.

The rules for this list:

- At most four reasons per side, biggest first. A reason shows only when **2 or more** speakers gave it.
- One quote per reason, the shortest one that states the reason. The rest sit behind "See all N".
- "For" is green and "against" is red, everywhere.
- "Gave no reason" is counted and shown, never hidden, so the list doesn't look more reasoned than the meeting was.

## Short frame summaries

Each place gets one plain sentence above the list, built from the counts with a fixed sentence pattern, not written
freely by a model:

> Most people who spoke against were worried about **privacy and their rights**.

The sentence follows from the data or it is not shown:

- It names the frame with the most speakers on that side, and only when that frame has at least 3 speakers and more
  speakers than the next one.
- In one place, plain counts are fine ("8 people"). Any comparison between places or years ("talked about money more
  than any other state", "rising") uses the share of recorded meetings with the thresholds in `CLAUDE.md`, "Trends
  Are Shares", and needs its proof behind the ⓘ.
- Across topics, the everyday frame gives the roll-up: "In Alabama, people who opposed these projects talked most
  about money and taxes."

## Privacy

- A frame tags **what was said**, never **who someone is**. We never infer a speaker's religion, health, politics or
  other sensitive traits from the frame they used ("Right and wrong" does not mean the speaker is religious).
- Residents are shown as "First L.". Minors are never named or quoted.
- The evidence quote is shortened for display and links to the source meeting.

## Status and next steps

| Step | State |
| --- | --- |
| 15-frame seed and `canonical_argument.frame_id` | Built |
| Curated reason list per question, `reason_family`, side-reason tags | Designed; the build is in progress |
| `everyday_label` on `policy_frame` | Proposed here |
| "Why people were against / for" block on the Data Stories | Planned with the side-reason build |
| Frame summary sentence and cross-topic roll-up | Planned after the block ships |
