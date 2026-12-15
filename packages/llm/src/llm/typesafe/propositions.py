"""The proposition registry and the v4 question builder for Jev topic readings (#1790, epic #1788).

Design v4 (``web_docs/docs/development/jev-topic-positions-design.md``) replaces the v1 per-topic for/against subject
(:mod:`llm.typesafe.topic_lean`, left untouched so the stored v1 readings stay valid) with **propositions**: one to
five policy actions per topic, each a verb phrase with a fixed direction. This module holds, as data:

- :data:`PROPOSITIONS`, keyed by topic slug: every curated topic (Parts A, B, D), the C2 per-item themes and the C3
  themes with their own propositions. Curated topics are keyed by the ``query_id`` in ``curated_topics.csv``;
  CivicSearch themes by :func:`theme_key` (the slugified theme name).
- :data:`REUSE`: C1 themes mapped to the curated proposition slugs whose readings they show.
- :data:`DESCRIPTIVE_ONLY` (C4 themes), :data:`DESCRIPTIVE_TOPICS` (Domestic violence) and :data:`NO_READING`
  (Racial issues; Religion, prayer, church).
- :data:`PREAMBLE`, the shared rules of 1.2, 1.3 and 1.6, sent once per call as part of the passage ``state``
  (:func:`build_state`) so the per-question text stays short (1.9).
- :func:`questions_for`, which builds the named Jev questions for one passage covering many propositions at once.

Jev returns probabilities, not text, and no reading is ever tied to a person (AGENTS.md, Privacy). Nothing here calls
Jev.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from llm.typesafe.client import choice

# --- Label sets (design 1.2, 1.3, 1.5) --------------------------------------------------------------------------
PUBLIC_PRESENCE_LABELS = (
    "for_only",
    "against_only",
    "both_heard",
    "no_stance",
    "did_not_speak",
    "unclear",
)
PUBLIC_BALANCE_LABELS = ("mostly_for", "mostly_against", "about_even")
OFFICIALS_LABELS = (
    "for_only",
    "against_only",
    "both_heard",
    "no_stance",
    "consent_vote",
    "procedural_only",
    "unclear",
)
OUTCOME_LABELS = (
    "adopted",
    "adopted_with_changes",
    "pilot_approved",
    "rejected",
    "repealed_or_removed",
    "referred_or_studied",
    "placed_on_ballot",
    "continued",
    "discussed_no_action",
    "no_item",
    "unclear",
)
ITEMS_LABELS = ("one_proposal", "several_different_proposals", "no_specific_proposal")
KINDS = ("policy", "siting", "continue", "repeal", "per_item")

# The cheap pre-filter outcome (1.9): "other" is ``item_present``.
PREFILTER_OUTCOME_LABELS = ("no_item", "unclear", "item_present")

PREAMBLE = """\
Rules for every question below. Read only the passage.
- The public means members of the public in open or item comment: residents, local business owners, advocacy \
groups, and professionals speaking as residents. It excludes elected officials, staff, police or department heads \
presenting, consultants, and an applicant, vendor or company presenting its own item.
- Role inference is tiered. First, explicit cues decide ("name and address for the record", "I live on", the chair \
calling public comment, "council member", "staff report"). Second, where the transcript has speaker-change marks \
(>>), a speaker inside a public-comment or public-hearing block is the public, unless the speaker is the chair, staff \
introducing the item, or the applicant presenting. Otherwise leave the comment out.
- Reasons are not positions. "The cost is high" or "cars fly past my house" is no_stance unless the speaker asks for \
or against the proposition.
- Reports of what residents said are not public comment. "We heard from neighbors who want a stop sign", "the emails \
we received" and "residents told staff" are staff or official summaries and count as did_not_speak, unless \
first-person testimony from the public also appears.
- A rhetorical question with a clear ask counts as a position. A question to staff does not. A question is not a \
stance, for the public or for officials.
- An alternative counts against this proposition only ("put it on Pine instead of Main" is against Main, and for \
Pine only if Pine is itself a proposal).
- Conditional support is support ("approve it if the hours are shorter" is for it).
- A consent or procedural vote: an item passed on a consent agenda or by unanimous vote with no discussion of it is \
consent_vote. If the only action was a vote to continue, table or refer, it is procedural_only. Do not show \
officials as having argued for an item that was never discussed.
- Answer each proposition on its own. A position on one proposition says nothing about another.
- Privacy. Read policy discussion only. Never infer or use a speaker's housing status, health, immigration status, \
race, religion or any other sensitive trait. Do not use details of an individual case, a named minor or student, a \
victim or a patient.
"""

_WORD = re.compile(r"[^a-z0-9]+")


def theme_key(name: str) -> str:
    """The PROPOSITIONS / REUSE key for a CivicSearch theme name ("Zoning regulations" -> "zoning-regulations")."""
    return _WORD.sub("-", name.lower()).strip("-")


@dataclass(frozen=True)
class Proposition:
    """One policy action with a fixed direction, read with its own questions (design 1.1)."""

    slug: str
    topic_slug: str
    topic_id: int
    verb_phrase: str  # always a verb phrase; "for" means for this phrase
    item: str  # short noun for the outcome labels
    excludes: str
    notes: str  # the worked examples from the design doc
    outcome_labels: tuple[str, ...]
    kind: str  # one of KINDS


def _outcomes(kind: str, flags: str) -> tuple[str, ...]:
    """The 1.5 subset for a proposition: p = pilots, b = ballot referral, r = removal of something existing."""
    have = {"discussed_no_action", "no_item", "unclear", "rejected", "continued"}
    if kind == "repeal":
        have |= {"repealed_or_removed", "referred_or_studied"}
    else:
        have |= {"adopted", "adopted_with_changes", "referred_or_studied"}
    if "p" in flags:
        have.add("pilot_approved")
    if "b" in flags:
        have.add("placed_on_ballot")
    if "r" in flags:
        have.add("repealed_or_removed")
    return tuple(label for label in OUTCOME_LABELS if label in have)


# A row is (short_name, verb_phrase, item, kind, notes) or the same plus a flags string.
_Row = tuple[str, ...]


def _topic(
    topic_slug: str, topic_id: int, excludes: str, rows: Sequence[_Row]
) -> tuple[Proposition, ...]:
    out = []
    for n, row in enumerate(rows, start=1):
        short, verb, item, kind, notes, *rest = row
        out.append(
            Proposition(
                slug=f"{topic_slug}.p{n}-{short}",
                topic_slug=topic_slug,
                topic_id=topic_id,
                verb_phrase=verb,
                item=item,
                excludes=excludes,
                notes=notes,
                outcome_labels=_outcomes(kind, rest[0] if rest else ""),
                kind=kind,
            )
        )
    return tuple(out)


def _per_item(
    theme: str,
    topic_id: int,
    p1_verb: str,
    p1_item: str,
    p1_notes: str,
    extra: Sequence[_Row] = (),
) -> tuple[Proposition, ...]:
    """C2 template: P1 = approve the identified item as proposed, plus the theme's general-rule propositions."""
    rows: list[_Row] = [("approve-item", p1_verb, p1_item, "per_item", p1_notes)]
    rows.extend(extra)
    return _topic(
        theme_key(theme),
        topic_id,
        "Passing mentions and items that are not this kind of decision.",
        rows,
    )


_E = "Passing mentions in lists, routine updates with no decision, and unrelated senses of the keywords."

_ROWS: dict[str, tuple[Proposition, ...]] = {}


def _add(props: tuple[Proposition, ...]) -> None:
    _ROWS[props[0].topic_slug] = props


# --- Part A: four big curated topics ----------------------------------------------------------------------------
_add(
    _topic(
        "homelessness-and-shelters",
        100018,
        "Passing mentions in lists of needs; budget lines read with no debate; police call summaries; routine "
        "point-in-time counts with no proposal (no_stance); warming centers announced only as a weather response; "
        "homeless pets; encampment in scouting, history or military senses.",
        [
            (
                "continue-existing",
                "continue or renew existing homeless shelter, housing or services at the current level",
                "existing homeless shelter or service",
                "continue",
                'Renewing a contract, grant or program at its current level. "Renew the soup kitchen grant" is for P1.',
            ),
            (
                "add-new-capacity",
                "fund or add new shelter, housing or service capacity for people experiencing homelessness",
                "new homeless shelter capacity",
                "policy",
                '"Renew the grant, but don\'t add overnight beds" is for P1 and against P2. "Please fund the warming center" is for P2. Silence about enforcement says nothing about P3 or P4.',
            ),
            (
                "camping-rules",
                "adopt or tighten rules on public camping or encampments",
                "camping rule",
                "policy",
                'Wording: "supports stricter public-camping rules". Repealing or suspending a rule is its own item, read as "repeal the camping rule".',
            ),
            (
                "clear-encampment",
                "clear or close a specific encampment",
                "encampment clearing",
                "policy",
                'An operational sweep is not evidence of support for a camping ordinance, and the reverse. "Close the camp at the school entrance after offering placements, but oppose a citywide ban" is for P4 and against P3.',
            ),
            (
                "site",
                "approve the proposed location for a homeless shelter, service site or housing project",
                "homeless shelter site",
                "siting",
                '"Fund it, but use the vacant clinic" is for P2 and against P5. Never rolled into P2.',
            ),
            # #2102: cities that send people elsewhere. Added after P5 so P1-P5 keep their slugs and question_versions.
            (
                "relocate-out",
                (
                    "fund or run a program that sends people experiencing homelessness out of the jurisdiction (bus "
                    "tickets, relocation or reunification travel), or limit shelter or services to local residents"
                ),
                "homeless relocation program",
                "policy",
                (
                    'Wording: "supports sending homeless people elsewhere". Clearing a camp without moving people out '
                    'of town is P4, not P6. A residency rule for shelter beds is for P6. "Help them get home" with no '
                    "program or rule named is no_stance. Funding beds for anyone who shows up is P2, and says nothing "
                    "about P6."
                ),
            ),
        ],
    )
)
_add(
    _topic(
        "traffic-safety",
        100010,
        "Automated cameras, speed bumps, road diets and roundabouts (own topics); traffic volume, queuing or access "
        "debates about a development unless a speaker takes a side on a concrete safety measure; parking; repaving; "
        "crash statistics with no proposal.",
        [
            (
                "install-measure",
                "install the requested or proposed street safety measure (crosswalk, signal, stop sign, traffic calming or school zone)",
                "street safety measure",
                "policy",
                '"Cars fly past my house" alone is no_stance.',
                "p",
            ),
            (
                "lower-speed-limit",
                "lower a speed limit",
                "speed limit change",
                "policy",
                '"Add the crossing but keep the speed limit" is for P1 and against P2.',
                "p",
            ),
            (
                "safety-plan",
                "adopt a safety plan or program (Vision Zero or a safety action plan)",
                "safety plan",
                "policy",
                "",
            ),
            (
                "location-design",
                "approve the proposed location or design of a safety measure",
                "safety measure location",
                "siting",
                '"Add the crosswalk, but at Oak not Elm" is for P1 and against P4. A design change the body adopts is adopted_with_changes.',
            ),
        ],
    )
)
_add(
    _topic(
        "parks-funding",
        100016,
        "Hours, scheduling, routine work orders, private facilities, descriptions of existing parks with no spending "
        "decision; parking, RV, mobile-home, industrial or business parks; pro-team stadium deals. Parkland dedication "
        "counts only when the body is deciding a land contribution or fee in lieu.",
        [
            (
                "approve-funding",
                "approve the identified parks funding or financing (budget line, contract, grant appropriation, bond, levy or impact fee)",
                "parks funding",
                "policy",
                "A grant application is referred_or_studied; acceptance or appropriation is adopted; less than proposed is adopted_with_changes.",
            ),
            (
                "refer-to-voters",
                "refer a parks bond or levy to voters",
                "parks bond referral",
                "policy",
                "Its own outcome, placed_on_ballot. Not adoption and not deferral.",
                "b",
            ),
            (
                "location-design",
                "approve the proposed location or design of a parks project",
                "parks project site",
                "siting",
                'Siting or design objections ("put the splash pad at Riverside") count here only, never against P1.',
            ),
        ],
    )
)
_add(
    _topic(
        "bike-lanes",
        100020,
        "A park loop with no transportation role; bike share or e-scooter contracts with no lane; bike racks; theft; "
        "motorcycles; incidental references to existing lanes in resurfacing updates; routine restriping (no_item).",
        [
            (
                "add-lane",
                "add or extend the proposed bike lane or bicycle facility on the named street or route",
                "bike lane",
                "policy",
                '"Put the protected lane on Pine instead of Main" is against Main, and for Pine if Pine is proposed.',
                "p",
            ),
            (
                "remove-lane",
                "remove, narrow or pause an existing bike lane",
                "bike lane removal",
                "repeal",
                'Written explicitly so that "keep the lane" reads as against P2.',
            ),
            (
                "bike-plan",
                "adopt a bicycle or Complete Streets plan that substantively addresses bicycle facilities",
                "bicycle plan",
                "policy",
                "",
            ),
        ],
    )
)

# --- Part B1: public-safety response topics ---------------------------------------------------------------------
_add(
    _topic(
        "violent-crime",
        100007,
        "Illustrative incidents and case details; statistics with no proposal.",
        [
            (
                "enforcement",
                "add policing or enforcement capacity",
                "policing capacity",
                "policy",
                '"Tell us what happened" is no_stance. Statistics with no proposal are no_stance.',
            ),
            (
                "prevention",
                "fund violence prevention or intervention programs",
                "violence prevention program",
                "policy",
                "",
            ),
            (
                "victim-services",
                "fund victim services",
                "victim services funding",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "theft-and-break-ins",
        100008,
        "Lost-property notices, audit or embezzlement theft, and isolated case reports.",
        [
            (
                "enforcement-recovery",
                "fund enforcement or recovery programs for theft",
                "theft enforcement program",
                "policy",
                "",
            ),
            (
                "physical-prevention",
                "fund physical or environmental prevention (lighting, locks, cameras on public property, design)",
                "theft prevention measure",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "youth-crime",
        100012,
        "Case material is removed before classification. Youth recreation and school discipline unless explicitly linked to juvenile justice.",
        [
            (
                "detention-penalties",
                "add juvenile detention capacity or tougher juvenile penalties",
                "juvenile detention or penalties",
                "policy",
                "",
            ),
            (
                "diversion",
                "fund diversion or youth intervention programs",
                "youth diversion program",
                "policy",
                '"Fund diversion instead of detention" is for P2 and against P1, not "both".',
            ),
            ("curfew", "adopt or keep a youth curfew", "youth curfew", "policy", ""),
        ],
    )
)
_add(
    _topic(
        "drugs-and-overdoses",
        100009,
        "Individual medical histories and incidental mentions. Cannabis licensing goes to its own theme.",
        [
            (
                "harm-reduction",
                "fund naloxone or harm-reduction programs",
                "harm-reduction program",
                "policy",
                "",
            ),
            (
                "treatment",
                "fund treatment and recovery",
                "treatment and recovery funding",
                "policy",
                "",
            ),
            (
                "enforcement",
                "increase drug enforcement or penalties",
                "drug enforcement",
                "policy",
                "Asking for decriminalization or less enforcement is against P3.",
            ),
        ],
    )
)
_add(
    _topic(
        "opioid-settlement",
        100901,
        "Litigation updates and receipt reports.",
        [
            (
                "allocate",
                "allocate opioid settlement funds to the proposed uses",
                "settlement allocation",
                "policy",
                "Uses are coded by funded purpose (treatment, prevention, harm reduction, enforcement, other). Naloxone for deputies is harm reduction, not enforcement. Reserved for later is continued; reallocated is adopted_with_changes.",
            ),
        ],
    )
)
# Domestic violence (100013) is descriptive only: see DESCRIPTIVE_TOPICS.

# --- Part B2: services ------------------------------------------------------------------------------------------
_add(
    _topic(
        "police-staffing",
        100011,
        "Routine staffing updates, equipment covered by other topics, individual discipline.",
        [
            (
                "add-positions",
                "add authorized police positions",
                "police positions",
                "policy",
                '"Maintain current staffing" counts as against P1.',
            ),
            (
                "pay-retention",
                "raise police pay or retention benefits",
                "police pay",
                "policy",
                "",
            ),
            (
                "budget-contract",
                "approve the police budget or labor contract as proposed",
                "police budget or contract",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "fire-and-ems",
        100015,
        "Incident summaries, mutual aid with no decision, inspections, burn bans.",
        [
            (
                "service-level",
                "increase the fire or EMS service level (staff, units, response)",
                "fire or EMS service level",
                "policy",
                "",
            ),
            (
                "delivery-model",
                "change the fire or EMS delivery model (provider switch, consolidation, contract vs department crews)",
                "delivery model change",
                "policy",
                "",
            ),
            ("station-site", "approve a station site", "station site", "siting", ""),
        ],
    )
)
_add(
    _topic(
        "school-safety",
        100014,
        "Student cases removed before classification. Discipline, drills with no debate, traffic-only items.",
        [
            (
                "sros",
                "keep or add school resource officers",
                "school resource officers",
                "policy",
                '"Keep current SROs, don\'t add more" is for P1; removing them is against.',
            ),
            (
                "physical-security",
                "add physical security measures at schools",
                "school physical security",
                "policy",
                "",
            ),
            (
                "threat-assessment",
                "fund threat-assessment or counseling programs",
                "threat-assessment program",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "immigration-and-sanctuary",
        100019,
        "A welcoming resolution with no cooperation terms is no_stance. Personal histories are excluded.",
        [
            (
                "limit-participation",
                "limit local participation in federal immigration enforcement (decline detainers, end information sharing, a sanctuary policy)",
                "limit on cooperation",
                "policy",
                "Opposite verb to P2; each meeting's item decides which applies. Headlines use the item's own verb. Outcomes separate a nonbinding resolution from a binding policy and from agreement renewal or termination.",
            ),
            (
                "expand-cooperation",
                "adopt or expand local cooperation with federal immigration enforcement (a 287(g) agreement, honoring detainers)",
                "cooperation agreement",
                "policy",
                "Opposite verb to P1.",
            ),
        ],
    )
)
_add(
    _topic(
        "animal-shelters",
        100017,
        "Adoption announcements, individual animal cases, wildlife, backyard chickens.",
        [
            (
                "capacity-funding",
                "fund or expand animal shelter capacity",
                "shelter capacity or funding",
                "policy",
                "",
            ),
            (
                "trap-neuter-return",
                "adopt or fund a trap-neuter-return program",
                "trap-neuter-return program",
                "policy",
                "",
            ),
            (
                "operator-change",
                "change the shelter operator or contract",
                "shelter operator change",
                "policy",
                "",
            ),
            (
                "ban-pet-sales",
                "ban retail pet-store sales or commercial breeding of dogs and cats",
                "pet-sale ban",
                "policy",
                "",
            ),
        ],
    )
)

# --- Part B3: newest curated topics -----------------------------------------------------------------------------
_add(
    _topic(
        "missing-middle-housing",
        100101,
        _E,
        [
            (
                "approve-project",
                "approve the named duplex, ADU or housing project",
                "housing project",
                "per_item",
                "ADUs are split out where they are a separate item.",
            ),
            (
                "allow-type",
                "allow the housing type more widely through a zoning change",
                "zoning change",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "road-diets",
        100102,
        "Work zones and routine restriping.",
        [
            (
                "named-segment",
                "reallocate lanes on the named road segment, permanent or pilot",
                "lane reallocation",
                "per_item",
                "",
                "p",
            ),
            (
                "policy-or-plan",
                "adopt a policy or plan with lane reallocations",
                "lane reallocation plan",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "backyard-chickens",
        100103,
        _E,
        [
            (
                "permit",
                "approve an individual permit to keep hens",
                "hen permit",
                "per_item",
                "",
            ),
            (
                "allow-hens",
                "allow keeping hens",
                "hen-keeping rule",
                "policy",
                '"Allow four hens, no roosters" is for P2; limits and conditions show in outcomes.',
            ),
        ],
    )
)
_add(
    _topic(
        "speed-cameras",
        100104,
        _E,
        [
            (
                "speed",
                "install, expand or renew speed cameras",
                "speed cameras",
                "policy",
                'Neutral cues: "fine revenue" and "administrative process". Pilot, rollout, vendor renewal, repeal and suspension are kept distinct.',
                "p",
            ),
            (
                "red-light",
                "install, expand or renew red-light cameras",
                "red-light cameras",
                "policy",
                "",
                "p",
            ),
            (
                "end-program",
                "end or suspend a traffic camera program",
                "camera program ending",
                "repeal",
                "Fixed polarity for repeal items.",
            ),
        ],
    )
)
_add(
    _topic(
        "speed-bumps",
        100105,
        _E,
        [
            (
                "install",
                "install the named speed device (bump, hump, table or cushion)",
                "speed device",
                "per_item",
                "Cushions vs full humps is a design alternative, not opposition.",
            ),
            (
                "remove",
                "remove an existing speed device",
                "speed device removal",
                "repeal",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "roundabouts",
        100106,
        _E,
        [
            (
                "build",
                "build the roundabout at the named intersection",
                "roundabout",
                "per_item",
                '"Build it at Oak, signal at Pine" is read per intersection.',
            ),
        ],
    )
)
_add(
    _topic(
        "gas-stations",
        100107,
        _E,
        [
            (
                "approve",
                "approve the named gas station or travel center",
                "gas station",
                "per_item",
                'Conditional approval ("no overnight truck parking") is adopted_with_changes.',
            ),
        ],
    )
)
_add(
    _topic(
        "artificial-turf",
        100108,
        _E,
        [
            (
                "install",
                "install or replace with synthetic turf at the named field",
                "synthetic turf",
                "per_item",
                "Replacing a worn synthetic field with a different infill is for P1.",
            ),
        ],
    )
)
_add(
    _topic(
        "solar-farms",
        100110,
        _E,
        [
            (
                "approve-project",
                "approve the named utility-scale solar project",
                "solar project",
                "per_item",
                "",
            ),
            (
                "siting-rule",
                "adopt or change a solar siting rule or moratorium",
                "solar siting rule",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "battery-storage",
        100111,
        "Vehicle, device and small backup batteries.",
        [
            (
                "approve-facility",
                "approve the named battery storage facility",
                "battery storage facility",
                "per_item",
                "",
            ),
            (
                "siting-rule",
                "adopt or change a storage siting rule",
                "storage siting rule",
                "policy",
                "",
            ),
        ],
    )
)
# Homeless encampments reuses A1 P3, P4 and P5 (same verb phrases, its own topic id and slugs); not P6 (#2102).
_add(
    tuple(
        Proposition(
            slug=f"homeless-encampments.p{n}-{src.slug.split('.', 1)[1].split('-', 1)[1]}",
            topic_slug="homeless-encampments",
            topic_id=100109,
            verb_phrase=src.verb_phrase,
            item=src.item,
            excludes=src.excludes,
            notes=f"{src.notes} Geographically limited rules and conditions are visible in outcomes.",
            outcome_labels=src.outcome_labels,
            kind=src.kind,
        )
        for n, src in enumerate(_ROWS["homelessness-and-shelters"][2:5], start=1)
    )
)

# --- Part D: the six existing readings, re-read under v4 --------------------------------------------------------
_add(
    _topic(
        "guns",
        100005,
        "A tool or device called a gun (staple, nail, glue, caulk, spray, paint, radar or speed gun, starting pistol); police service weapons; shooting reports with no limit debated; gunshot-detection technology. Violence-interruption programs go to Violent crime.",
        [
            (
                "gun-measure",
                "adopt or tighten a local limit on firearms",
                "gun-control measure",
                "policy",
                "",
            ),
            (
                "siting",
                "approve the proposed location of a gun range, shop or show",
                "gun range, shop or show site",
                "siting",
                "Siting objections never count against the gun measure itself.",
            ),
        ],
    )
)
_add(
    _topic(
        "short-term-rentals",
        100003,
        "A host presenting their own application is excluded from public comment.",
        [
            (
                "permit",
                "approve the named short-term rental permit",
                "short-term rental permit",
                "per_item",
                '"The guests left trash" is no_stance.',
            ),
            (
                "operating-rules",
                "adopt tighter short-term rental operating rules",
                "operating rules",
                "policy",
                "",
            ),
            (
                "moratorium-cap",
                "adopt a moratorium or cap on short-term rentals",
                "moratorium or cap",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "pickleball",
        100006,
        _E,
        [
            (
                "build-courts",
                "build or convert pickleball courts at the named site",
                "pickleball courts",
                "per_item",
                '"Build them at the community center instead" is read against the site, not against pickleball.',
            ),
            (
                "operating-limits",
                "adopt operating limits on pickleball courts (hours, lights)",
                "operating limits",
                "policy",
                "",
            ),
        ],
    )
)
_add(
    _topic(
        "license-plate-readers",
        100004,
        _E,
        [
            (
                "procure",
                "buy, renew or expand license plate readers",
                "license plate readers",
                "policy",
                "",
            ),
            (
                "limits",
                "adopt data retention or sharing limits for license plate reader data",
                "data limits",
                "policy",
                "",
            ),
            ("remove", "remove license plate readers", "reader removal", "repeal", ""),
        ],
    )
)
_add(
    _topic(
        "water-fluoridation",
        100002,
        _E,
        [
            (
                "fluoridate",
                "fluoridate community drinking water",
                "water fluoridation",
                "policy",
                "The five v1 positions (require everywhere, local choice, no opinion, oppose local choice, ban everywhere) stay in topic_lean for the stored readings; v4 reads the presence labels.",
            ),
            (
                "refer-to-voters",
                "refer the fluoridation question to voters",
                "fluoridation referral",
                "policy",
                '"Let the voters decide" no longer reads as support for P1.',
                "b",
            ),
        ],
    )
)
_add(
    _topic(
        "data-centers",
        100001,
        _E,
        [
            (
                "approve-project",
                "approve the named data center project",
                "data center project",
                "per_item",
                "",
            ),
            (
                "siting",
                "allow a data center at the proposed location or district",
                "data center site",
                "siting",
                '"Allow in the industrial district, deny this project" keeps both positions.',
            ),
            (
                "mitigation",
                "require water or power mitigation, or industrial utility rates, for the data center",
                "data center mitigation",
                "policy",
                'Conditional support ("only with water mitigation") is for P1 and for P3.',
            ),
        ],
    )
)

# --- Part C2: per-item themes (16) ------------------------------------------------------------------------------
for _t in (
    _per_item(
        "Zoning regulations",
        77,
        "approve the identified rezoning application as proposed",
        "rezoning",
        "Two rezonings with separate votes are two episodes. Two parcels in one hearing and one vote: no headline.",
        [
            (
                "code-amendment",
                "adopt the zoning code amendment",
                "zoning code amendment",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Land use",
        78,
        "approve the identified land-use application (subdivision or site plan) as proposed",
        "land-use approval",
        "",
        [
            (
                "plan-amendment",
                "adopt the plan or map amendment",
                "plan amendment",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Development projects",
        69,
        "approve the identified development project as proposed",
        "development project",
        '"Approve phase one only" is adopted_with_changes. Phased projects are read by phase.',
    ),
    _per_item(
        "Downtown development",
        56,
        "approve the identified downtown project as proposed",
        "downtown project",
        "",
        [
            ("adopt-plan", "adopt the downtown plan", "downtown plan", "policy", ""),
            (
                "incentive",
                "approve the downtown incentive or subsidy",
                "downtown incentive",
                "policy",
                "",
            ),
        ],
    ),
    _per_item(
        "Annexation process",
        0,
        "approve the identified annexation as proposed",
        "annexation",
        "",
        [
            (
                "service-agreement",
                "approve the annexation service agreement",
                "service agreement",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Alcohol licensing",
        14,
        "approve the identified alcohol license issue or renewal as proposed",
        "alcohol license",
        "",
        [
            (
                "restrictions",
                "adopt hours or other restrictions on alcohol sales",
                "alcohol restrictions",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Cannabis regulation",
        16,
        "approve the identified cannabis business license or location as proposed",
        "cannabis license",
        "",
        [
            (
                "allow-business",
                "allow the cannabis business type",
                "cannabis business type",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Business licensing",
        9,
        "issue or renew the identified business license as proposed",
        "business license",
        "",
        [
            (
                "sanctions-fees",
                "approve sanctions or fee relief for business licensing",
                "license sanctions or fee relief",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Building setbacks",
        105,
        "approve the identified setback variance as proposed",
        "setback variance",
        "",
        [
            (
                "code-amendment",
                "adopt the setback code amendment",
                "setback code amendment",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Fencing issues",
        3,
        "approve the identified fence permit or variance as proposed",
        "fence permit",
        "",
        [
            (
                "rule-change",
                "adopt the fence rule change",
                "fence rule change",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Signage regulations",
        54,
        "approve the identified sign permit as proposed",
        "sign permit",
        "",
        [
            (
                "sign-rule",
                "adopt the sign rule (billboards, digital signs)",
                "sign rule",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Airport operations",
        2,
        "approve the named airport expansion or capital project as proposed",
        "airport project",
        "Keeping the airport open is not the question.",
        [
            (
                "operating-restrictions",
                "adopt airport operating restrictions",
                "airport restrictions",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Events and celebrations",
        64,
        "approve the identified event permit as proposed",
        "event permit",
        "",
        [
            (
                "street-closure",
                "approve the street closure for the event",
                "street closure",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Public art",
        5,
        "approve the identified public art appropriation as proposed",
        "public art appropriation",
        "",
        [
            (
                "select-work",
                "approve the selection of the work",
                "art selection",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Sports facilities",
        24,
        "approve the identified sports facility project as proposed",
        "sports facility project",
        "",
        [
            (
                "financing",
                "approve the financing of the sports facility",
                "sports facility financing",
                "policy",
                "",
            )
        ],
    ),
    _per_item(
        "Swimming pools",
        15,
        "open, renovate or close the pool, named as the verb phrase of the item on the agenda",
        "pool action",
        'Never a neutral "pool decision". "Keep the pool open" when the item is closure counts against "close the pool". The headline uses the item\'s verb.',
    ),
):
    _add(_t)


# --- Part C3: themes with their own propositions (19) -----------------------------------------------------------
def _theme(theme: str, topic_id: int, rows: Sequence[_Row]) -> None:
    _add(
        _topic(
            theme_key(theme),
            topic_id,
            "Passing mentions and descriptive items with no proposal.",
            rows,
        )
    )


_theme(
    "Budget discussions",
    121,
    [
        ("adopt-budget", "adopt the identified budget version", "budget", "policy", ""),
        (
            "amendment",
            "approve the named budget amendment or reallocation",
            "budget amendment",
            "policy",
            "",
        ),
    ],
)
_theme(
    "Local taxation",
    74,
    [
        (
            "tax-change",
            "approve the named tax change (raise, renew, reduce or repeal, as stated in the label)",
            "tax change",
            "policy",
            "",
            "r",
        ),
        (
            "ballot",
            "place the tax change on the ballot",
            "tax ballot referral",
            "policy",
            "",
            "b",
        ),
    ],
)
_theme(
    "Municipal bonds",
    12,
    [
        (
            "authorize",
            "authorize the named bond issuance",
            "bond issuance",
            "policy",
            "Refunding stays descriptive.",
        ),
        (
            "refer-to-voters",
            "refer the bond issuance to voters",
            "bond referral",
            "policy",
            "",
            "b",
        ),
    ],
)
_theme(
    "Debt management",
    96,
    [
        (
            "new-debt",
            "take on new debt",
            "new debt",
            "policy",
            "Refinancing without new principal stays descriptive.",
        )
    ],
)
_theme(
    "Salary and compensation",
    95,
    [
        (
            "pay-change",
            "approve the named pay change for the named group",
            "pay change",
            "per_item",
            "Several groups are read separately.",
        )
    ],
)
_theme(
    "Water management",
    110,
    [
        (
            "rate-change",
            "approve the water rate change",
            "water rate change",
            "policy",
            "",
        ),
        (
            "infrastructure",
            "approve the water infrastructure project",
            "water project",
            "policy",
            "",
        ),
        (
            "conservation-rule",
            "adopt the water conservation rule",
            "conservation rule",
            "policy",
            "",
        ),
    ],
)
_theme(
    "Sewer infrastructure",
    97,
    [
        (
            "rate-charge",
            "approve the sewer rate or connection charge",
            "sewer rate",
            "policy",
            "",
        ),
        (
            "extension",
            "approve the sewer extension or capacity project",
            "sewer project",
            "policy",
            "",
        ),
        (
            "connection-requirement",
            "adopt a sewer connection requirement",
            "connection requirement",
            "policy",
            "",
        ),
    ],
)
_theme(
    "Stormwater management",
    109,
    [
        (
            "fee",
            "adopt the stormwater fee or its design",
            "stormwater fee",
            "policy",
            "",
        ),
        (
            "drainage-project",
            "approve the drainage project",
            "drainage project",
            "policy",
            "",
        ),
        ("rule", "adopt the stormwater rule", "stormwater rule", "policy", ""),
    ],
)
_theme(
    "Waste management",
    89,
    [
        (
            "contract",
            "award or renew the waste contract",
            "waste contract",
            "policy",
            "",
        ),
        (
            "rate-change",
            "approve the waste rate change",
            "waste rate change",
            "policy",
            "",
        ),
        (
            "service-change",
            "approve the waste service change",
            "waste service change",
            "policy",
            "",
        ),
    ],
)
_theme(
    "Affordable housing",
    83,
    [
        (
            "funding",
            "fund affordable housing",
            "affordable housing funding",
            "policy",
            "",
        ),
        (
            "program-rules",
            "adopt the affordable housing program rules",
            "program rules",
            "policy",
            "",
        ),
        (
            "site",
            "approve the proposed site for affordable housing",
            "affordable housing site",
            "siting",
            "",
        ),
    ],
)
_theme(
    "Tenant issues",
    73,
    [
        (
            "protection",
            "adopt the named tenant protection (inspections, just-cause or rent limits, each read separately)",
            "tenant protection",
            "policy",
            "",
        )
    ],
)
_theme(
    "Public transit",
    55,
    [
        ("expand-service", "expand transit service", "transit service", "policy", ""),
        (
            "route-stop",
            "approve the route or stop change",
            "route or stop change",
            "policy",
            "",
        ),
        ("fare-change", "approve the fare change", "fare change", "policy", ""),
    ],
)
_theme(
    "Sidewalk infrastructure",
    59,
    [
        ("build", "build the sidewalk", "sidewalk", "policy", ""),
        (
            "financing",
            "approve the sidewalk financing or assessment",
            "sidewalk financing",
            "policy",
            "",
        ),
        (
            "alignment",
            "approve the sidewalk alignment",
            "sidewalk alignment",
            "siting",
            "",
        ),
    ],
)
_theme(
    "Street lighting",
    47,
    [
        (
            "lighting-change",
            "approve the named lighting change (add, upgrade or dim)",
            "lighting change",
            "policy",
            "",
        )
    ],
)
_theme(
    "Tree management",
    34,
    [
        (
            "ordinance",
            "adopt the tree ordinance change",
            "tree ordinance",
            "policy",
            "",
        ),
        ("removal", "approve the named tree removal", "tree removal", "per_item", ""),
        (
            "planting",
            "fund the tree planting program",
            "planting program",
            "policy",
            "",
        ),
    ],
)
_theme(
    "Climate sustainability",
    91,
    [
        ("plan-goal", "adopt the climate plan or goal", "climate plan", "policy", ""),
        (
            "binding-rule",
            "adopt the binding climate rule",
            "climate rule",
            "policy",
            "",
        ),
        ("funding", "fund the climate action", "climate funding", "policy", ""),
    ],
)
_theme(
    "Parking issues",
    29,
    [
        (
            "fees-meters",
            "adopt parking fees or meters",
            "parking fees",
            "policy",
            "No topic-level reading.",
        ),
        (
            "residential-permits",
            "adopt residential parking permits",
            "residential permits",
            "policy",
            "",
        ),
        ("minimums", "adopt parking minimums", "parking minimums", "policy", ""),
        (
            "enforcement",
            "increase parking enforcement",
            "parking enforcement",
            "policy",
            "",
        ),
    ],
)
_theme(
    "Public libraries",
    45,
    [
        (
            "funding",
            "increase or maintain library funding, hours or services",
            "library funding",
            "policy",
            "A cut is against P1. Patron details are excluded.",
        ),
        (
            "named-decision",
            "approve the named collection or program access decision",
            "library access decision",
            "per_item",
            "",
        ),
    ],
)
_theme(
    "Children, youth, childcare",
    52,
    [
        (
            "fund-program",
            "fund or continue the named program",
            "children's program",
            "continue",
            "",
        ),
        (
            "discontinue",
            "discontinue the named program",
            "program discontinuation",
            "repeal",
            "",
        ),
    ],
)

# --- Curated topics built from C3 themes (#1844) ------------------------------------------------------------------
# Five themes became curated topics with their own keyword links. They read the same propositions as the theme(s) they
# come from, under the curated topic's own id and slugs, so the two never drift apart.
# Wording that names the topic outright (#2113), keyed by the curated slug. Same fix as homelessness p1/p2/p5 (#2089):
# an unanchored phrase like "approve the drainage project" made Jev read any approved project as for. The theme rows
# the curated topics copy from keep their own wording, so only these five curated topics re-read.
_ANCHORED: dict[str, tuple[str, str]] = {
    "budget.p1-adopt-budget": ("adopt the identified version of the government's annual budget", "annual budget"),
    "budget.p2-amendment": (
        "approve the named amendment or reallocation of funds within the government's budget",
        "government budget amendment",
    ),
    "local-taxation.p1-tax-change": (
        "approve the named local tax change (property, sales, lodging, millage or other tax; raise, renew, reduce or repeal, as stated in the label)",
        "local tax change",
    ),
    "local-taxation.p2-ballot": (
        "place the named local tax change (property, sales, lodging, millage or levy) on the ballot for voters",
        "local tax ballot referral",
    ),
    "zoning-regulations.p1-approve-item": (
        "approve the identified rezoning request (a zoning map change) as proposed",
        "rezoning",
    ),
    "zoning-regulations.p2-code-amendment": (
        "adopt the amendment to the zoning code (the text of the zoning ordinance)",
        "zoning code amendment",
    ),
    "affordable-housing.p1-funding": (
        "fund affordable housing for low- and moderate-income households",
        "affordable housing funding",
    ),
    "affordable-housing.p2-program-rules": (
        "adopt the rules of a local affordable housing program (eligibility, income limits or set-asides)",
        "affordable housing program rules",
    ),
    "affordable-housing.p3-site": (
        "approve the proposed site for an affordable apartment building or housing development",
        "affordable housing site",
    ),
    "water-sewer-stormwater.p1-rate-change": (
        "approve the water utility rate change for drinking water customers (alone or as a combined water and sewer rate)",
        "water utility rate change",
    ),
    "water-sewer-stormwater.p2-infrastructure": (
        "approve the drinking water supply, treatment or distribution infrastructure project",
        "drinking water project",
    ),
    "water-sewer-stormwater.p3-conservation-rule": (
        "adopt the water conservation rule (limits on how residents may use water)",
        "water conservation rule",
    ),
    "water-sewer-stormwater.p4-rate-charge": (
        "approve the sewer utility rate or sewer connection charge (alone or as a combined water and sewer rate)",
        "sewer rate",
    ),
    "water-sewer-stormwater.p5-extension": (
        "approve the sewer line extension or wastewater treatment capacity project",
        "sewer project",
    ),
    "water-sewer-stormwater.p6-connection-requirement": (
        "adopt a requirement that properties connect to the public sewer system",
        "sewer connection requirement",
    ),
    "water-sewer-stormwater.p7-fee": (
        "adopt the stormwater utility fee or its design",
        "stormwater fee",
    ),
    "water-sewer-stormwater.p8-drainage-project": (
        "approve the stormwater drainage project",
        "stormwater drainage project",
    ),
    "water-sewer-stormwater.p9-rule": (
        "adopt the stormwater management rule for runoff and drainage",
        "stormwater rule",
    ),
}


# Propositions that exist only on the curated topic (#2119: residents argue density, abatements, special assessments
# and rental assistance separately), as (short_name, verb_phrase, item, kind, notes) rows numbered after the theme rows.
_CURATED_EXTRA: dict[str, tuple[_Row, ...]] = {
    "zoning-regulations": (
        ("density", "allow higher-density housing in the named area", "higher-density zoning", "policy", ""),
    ),
    "local-taxation": (
        ("abatement", "approve the named local tax abatement or tax incentive", "tax abatement", "policy", ""),
        ("special-assessment", "approve the named special assessment on properties", "special assessment", "policy", ""),
    ),
    "affordable-housing": (
        ("rental-assistance", "fund rental assistance for low-income households", "rental assistance", "policy", ""),
    ),
}


def _curated_from_themes(topic_slug: str, topic_id: int, themes: Sequence[str]) -> None:
    props: list[Proposition] = []
    for theme in themes:
        for prop in _ROWS[theme_key(theme)]:
            key = prop.slug.split(".", 1)[1].split("-", 1)[-1]  # "p2-rate-change" -> "rate-change"
            n = len(props) + 1
            slug = f"{topic_slug}.p{n}-{key}"
            verb, item = _ANCHORED.get(slug, (prop.verb_phrase, prop.item))
            props.append(
                replace(prop, slug=slug, topic_slug=topic_slug, topic_id=topic_id, verb_phrase=verb, item=item)
            )
    for short, verb, item, kind, notes, *rest in _CURATED_EXTRA.get(topic_slug, ()):
        props.append(
            replace(
                props[0],
                slug=f"{topic_slug}.p{len(props) + 1}-{short}",
                verb_phrase=verb,
                item=item,
                notes=notes,
                outcome_labels=_outcomes(kind, rest[0] if rest else ""),
                kind=kind,
            )
        )
    _add(tuple(props))


_curated_from_themes("budget", 100112, ["Budget discussions"])
_curated_from_themes("debt-and-bonds", 100113, ["Debt management", "Municipal bonds"])
_curated_from_themes(
    "water-sewer-stormwater", 100114, ["Water management", "Sewer infrastructure", "Stormwater management"]
)
_curated_from_themes("alcohol-licensing", 100115, ["Alcohol licensing"])
_curated_from_themes("parking", 100116, ["Parking issues"])
_curated_from_themes("zoning-regulations", 100117, ["Zoning regulations"])
_curated_from_themes("land-use", 100118, ["Land use"])
_curated_from_themes("development-projects", 100119, ["Development projects"])
_curated_from_themes("downtown-development", 100120, ["Downtown development"])
_curated_from_themes("annexation", 100121, ["Annexation process"])
_curated_from_themes("cannabis-regulation", 100122, ["Cannabis regulation"])
_curated_from_themes("business-licensing", 100123, ["Business licensing"])
_curated_from_themes("building-setbacks", 100124, ["Building setbacks"])
_curated_from_themes("fencing-issues", 100125, ["Fencing issues"])
_curated_from_themes("signage-regulations", 100126, ["Signage regulations"])
_curated_from_themes("airport-operations", 100127, ["Airport operations"])
_curated_from_themes("events-and-celebrations", 100128, ["Events and celebrations"])
_curated_from_themes("public-art", 100129, ["Public art"])
_curated_from_themes("sports-facilities", 100130, ["Sports facilities"])
_curated_from_themes("swimming-pools", 100131, ["Swimming pools"])
_curated_from_themes("local-taxation", 100132, ["Local taxation"])
_curated_from_themes("salary-and-compensation", 100133, ["Salary and compensation"])
_curated_from_themes("waste-management", 100134, ["Waste management"])
_curated_from_themes("affordable-housing", 100135, ["Affordable housing"])
_curated_from_themes("tenant-issues", 100136, ["Tenant issues"])
_curated_from_themes("public-transit", 100137, ["Public transit"])
_curated_from_themes("sidewalk-infrastructure", 100138, ["Sidewalk infrastructure"])
_curated_from_themes("street-lighting", 100139, ["Street lighting"])
_curated_from_themes("tree-management", 100140, ["Tree management"])
_curated_from_themes("climate-sustainability", 100141, ["Climate sustainability"])
_curated_from_themes("public-libraries", 100142, ["Public libraries"])
_curated_from_themes("children-youth-childcare", 100143, ["Children, youth, childcare"])

PROPOSITIONS: dict[str, tuple[Proposition, ...]] = dict(_ROWS)


def _slugs(*topics: str) -> tuple[str, ...]:
    return tuple(p.slug for t in topics for p in PROPOSITIONS[t])


# --- Part C1: curated readings reused by broad themes (12) ------------------------------------------------------
REUSE: dict[str, tuple[str, ...]] = {
    "Homelessness issues": _slugs("homelessness-and-shelters"),
    "Gun violence": _slugs("guns"),
    "Drugs": _slugs("drugs-and-overdoses"),
    "Fire department": _slugs("fire-and-ems"),
    "Emergency Medical Services": _slugs("fire-and-ems"),
    "Bicycle transportation": _slugs("bike-lanes"),
    "Surveillance cameras": _slugs("license-plate-readers", "speed-cameras"),
    "Parks and Recreation": _slugs("parks-funding"),
    "Animal issues": _slugs("animal-shelters"),
    "Traffic management": _slugs("traffic-safety"),
    "Turf and grass": _slugs("artificial-turf"),
    "Renewable energy": _slugs("solar-farms", "battery-storage"),
}

# --- Part C4: descriptive only (26 themes), and the two with no reading of any kind -----------------------------
DESCRIPTIVE_ONLY: frozenset[str] = frozenset(
    {
        "Local governance", "Language matters", "Insurance discussions", "Data analysis", "Food and dining",
        "Grant funding", "Equipment maintenance/replacement", "Non-profit fundraising", "Color references",
        "Bidding process", "Training and certification", "Financial audit", "Property ownership",
        "Roof, stairs, siding", "Building construction", "Contract negotiations", "Permit processes",
        "Planning process", "Vehicles and transportation", "Safety and security", "Police matters",
        "Boating and beaches", "Job applications", "Legal matters", "Education, schools, students",
        "Healthcare issues",
    }
)  # fmt: skip
NO_READING: frozenset[str] = frozenset({"Racial issues", "Religion, prayer, church"})
# Curated topics with no topic-level reading (B1): Domestic violence, id 100013, query_id domestic-violence. Access to
# health care (100144, #2292) and Jobs and workforce (100145, #2312) are descriptive like the "Healthcare issues" theme until its own questions are written.
DESCRIPTIVE_TOPICS: frozenset[str] = frozenset(
    {
        "domestic-violence",
        "viral",
        "access-to-health-care",
        "jobs-and-workforce",
        "entertainment",
    }
)


def all_propositions() -> tuple[Proposition, ...]:
    """Every proposition in the registry, in registry order."""
    return tuple(p for props in PROPOSITIONS.values() for p in props)


# --- Question builder -------------------------------------------------------------------------------------------
_OUTCOME_TEXT = {
    "adopted": "It was approved, adopted, funded or authorized as proposed",
    "adopted_with_changes": "It was approved with material conditions or amendments, or for less than proposed",
    "pilot_approved": "A time-limited pilot or trial was approved",
    "rejected": "It was denied, voted down or dropped",
    "repealed_or_removed": "An existing rule, program, facility or authorization was repealed, ended or removed",
    "referred_or_studied": "It was sent to staff, a committee or a study, and nothing is decided yet",
    "placed_on_ballot": "It was referred to voters",
    "continued": "It was tabled, continued or postponed to a later meeting",
    "discussed_no_action": "It was discussed with no vote or action",
    "no_item": "No item on it came up in this part of the meeting",
    "unclear": "A decision was made, but the passage does not show which",
}


def _phrase(prop: Proposition, item_names: Mapping[str, str] | None) -> str:
    item_name = (item_names or {}).get(prop.slug)
    return f"{prop.verb_phrase} ({item_name})" if item_name else prop.verb_phrase


def _public_presence(phrase: str, item: str) -> dict[str, str]:
    # Labels are generic: the question line names the proposition, so the verb phrase isn't repeated per label (1.9).
    return {
        "for_only": "Public comment that took a side was for it; none against was heard",
        "against_only": "Public comment that took a side was against it; none for was heard",
        "both_heard": "Public comment both for and against it was heard",
        "no_stance": f"The public spoke about the {item} but took no side on it",
        "did_not_speak": f"No member of the public spoke about the {item}",
        "unclear": "Cut off or garbled, or it cannot be told who is speaking or what they ask for",
    }


def _public_balance(phrase: str) -> dict[str, str]:
    return {
        "mostly_for": "Most public comment that took a side was for it",
        "mostly_against": "Most public comment that took a side was against it",
        "about_even": "Public comment that took a side was about evenly split",
    }


def _officials(phrase: str) -> dict[str, str]:
    return {
        "for_only": "Elected officials who took a side were for it; none against",
        "against_only": "Elected officials who took a side were against it; none for",
        "both_heard": "Elected officials both for and against it spoke or voted",
        "no_stance": "Officials discussed it but took no side (a question is not a stance)",
        "consent_vote": "Passed on consent or unanimously with no discussion of it",
        "procedural_only": "The only action was a vote to continue, table or refer it",
        "unclear": "The passage does not show what the elected officials did",
    }


def questions_for(
    props: Sequence[Proposition],
    *,
    balance: bool,
    full: bool = True,
    item_names: Mapping[str, str] | None = None,
    public: bool = True,
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """The Jev questions for one passage covering many propositions at once (design 1.9).

    Returns ``(questions, key_to_slug)``. ``n`` is the 1-based position of the proposition in ``props`` (stable for
    the call); ``key_to_slug`` maps ``"{n}"`` to the proposition slug, so an answer key ``"2.officials"`` reads back
    as ``key_to_slug["2"]``. Keys per proposition when ``full``: ``"{n}.public_presence"``, ``"{n}.officials"``,
    ``"{n}.outcome"``, and ``"{n}.public_balance"`` only when ``balance`` (turns separable, 1.2). One shared
    ``"items"`` question is always added. ``full=False`` is the cheap pre-filter for an episode with no
    public-comment cue, vote language or listed decision: only ``items`` plus a reduced ``"{n}.outcome"`` of
    ``no_item`` / ``unclear`` / ``item_present``. ``item_names`` maps a proposition slug to the item named by the paid
    meeting analysis (1.8), so only the matching proposition names it. The shared rules in :data:`PREAMBLE` and each
    proposition's exclusions and worked examples travel once in the passage state (:func:`build_state`), not here.

    ``public=False`` leaves out ``public_presence`` and ``public_balance``. The paid screen always passes it (#3043):
    Jev reads captions with no speaker names, so it can't tell a resident from an official, and on Athens, AL it said
    the public did not speak while nine residents took sides. Who spoke and which side they took come from the
    full-meeting Gemini + Claude pass instead (#3042). The default stays ``True`` because :func:`question_version`
    hashes the full set: the stored versions, and the outcome and officials readings filed under them, don't change.
    """
    questions: dict[str, dict[str, Any]] = {}
    key_to_slug: dict[str, str] = {}
    for n, prop in enumerate(props, start=1):
        key_to_slug[str(n)] = prop.slug
        phrase = _phrase(prop, item_names)
        if full and public:
            questions[f"{n}.public_presence"] = choice(
                f"Public comment on proposition {n}: {phrase}.",
                _public_presence(phrase, prop.item),
            )
            if balance:
                questions[f"{n}.public_balance"] = choice(
                    f"Balance of public comment that took a side on proposition {n}: {phrase}.",
                    _public_balance(phrase),
                )
        if full:
            questions[f"{n}.officials"] = choice(
                f"The elected officials on proposition {n}: {phrase}.",
                _officials(phrase),
            )
            outcome = {label: _OUTCOME_TEXT[label] for label in prop.outcome_labels}
        else:
            outcome = {
                "no_item": f"No item on {prop.item} came up in this part of the meeting",
                "unclear": "The passage is cut off or garbled, so it cannot be told",
                "item_present": f"An item on {prop.item} came up",
            }
        questions[f"{n}.outcome"] = choice(
            f"What happened to proposition {n}: {phrase}.", outcome
        )
    questions["items"] = choice(
        "How many different proposals does this passage cover?",
        {
            "one_proposal": "One proposal, or several parts of one proposal",
            "several_different_proposals": "Several materially different proposals handled in one unseparated block",
            "no_specific_proposal": "No specific proposal, only general discussion",
        },
    )
    return questions, key_to_slug


# Speaker turns (#1995). Most captions (about 77%) carry no ">>" speaker marks, so a resident's words run straight on
# from the chair's call. Mark a new turn after the chair hands the floor over, and before a speaker introduces
# themself, so the passage Jev reads shows the change the way PREAMBLE describes. Nothing else in the text changes.
PASSAGE_FORMAT = "turns-v1"
_TURN_AFTER = re.compile(
    r"\b(?:next speaker|name and address for the record|you may begin|go ahead when you(?:'re| are) ready)\b[.,:;!]?",
    re.IGNORECASE,
)
_TURN_BEFORE = re.compile(r"\b(?=my name is\b)", re.IGNORECASE)
_HAS_MARK_NEAR = re.compile(r"^\s*>>")


def mark_turns(passage: str) -> str:
    """The passage with a ``>>`` speaker mark after each floor hand-over cue and before each "my name is", unless a
    mark is already there. Idempotent."""

    def after(m: re.Match[str]) -> str:
        rest = passage[m.end() :]
        return m.group(0) if _HAS_MARK_NEAR.match(rest) else m.group(0) + " >>"

    out = _TURN_AFTER.sub(after, passage)
    parts: list[str] = []
    last = 0
    for m in _TURN_BEFORE.finditer(out):
        head = out[last : m.start()]
        # A short greeting right after a mark ("... for the record. >> Good evening. My name is") is the same
        # speaker: no second mark when at most 25 characters were said since the last one.
        so_far = "".join(parts) + head
        since = so_far.rsplit(">>", 1)[1] if ">>" in so_far else None
        parts.append(head if since is not None and len(since.strip()) <= 25 else head + ">> ")
        last = m.start()
    parts.append(out[last:])
    return "".join(parts)


def question_version(prop: Proposition) -> str:
    """12-hex sha256 of the proposition's full question wording plus :data:`PREAMBLE` and :data:`PASSAGE_FORMAT`, so
    rewording a question, or changing what the passage shows Jev, re-reads."""
    questions, _ = questions_for([prop], balance=True, full=True)
    payload = json.dumps(
        {
            "passage_format": PASSAGE_FORMAT,
            "preamble": PREAMBLE,
            "notes": proposition_notes([prop]),
            "questions": questions,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


def proposition_notes(props: Sequence[Proposition]) -> str:
    """Each proposition's exclusions and worked examples, numbered as in :func:`questions_for` (sent once per call)."""
    lines = []
    seen: dict[str, int] = {}
    for n, prop in enumerate(props, start=1):
        parts = [f"Proposition {n}: {prop.verb_phrase}."]
        if prop.excludes and prop.excludes in seen:
            parts.append(
                f"Does not count: the same as proposition {seen[prop.excludes]}."
            )
        elif prop.excludes:
            seen[prop.excludes] = n
            parts.append(f"Does not count: {prop.excludes}")
        if prop.notes:
            parts.append(f"Examples: {prop.notes}")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def build_state(passage: str, props: Sequence[Proposition] = ()) -> str:
    """The call ``state``: the shared rules, then the propositions' exclusions and examples, once each, then the
    passage. Pass the same ``props`` (same order) as :func:`questions_for`."""
    notes = proposition_notes(props)
    head = f"{PREAMBLE}\nPropositions:\n{notes}\n" if notes else f"{PREAMBLE}\n"
    return f"{head}Passage:\n{mark_turns(passage)}"
