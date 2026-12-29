"""#4617: keep dbt_project/macros/redact_person_names.sql in sync with core_lib.privacy.names address rules.

Postgres-free checks:
  - macro compiles as Jinja2 and emits valid inline SQL regexp_replace calls;
  - every regex is Postgres-ARE-safe (no \\b, no lookbehinds, no scoped inline flags like (?i:));
  - the macro's street-suffix list matches core_lib.privacy.names.STREET_SUFFIX exactly;
  - running the compiled regex chain (simulated with Python re) matches NameRedactor on all personal/speaker/
    bare/sign-up-sheet/trailing-word/non-address cases, and documents the deliberate fail-closed difference on
    business/public-place addresses (#4420, #4602) and the open #4616 place-word surname cases.
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import pytest

from core_lib.privacy import ADDRESS_MASK, NameRedactor, names as privacy_names

REPO_ROOT = Path(__file__).resolve().parents[1]
MACRO_PATH = REPO_ROOT / "dbt_project/macros/redact_person_names.sql"

REDACTOR = NameRedactor(public_figures=frozenset())

# Cases where BOTH the dbt macro and NameRedactor must mask the address and keep trailing words/punctuation.
SHARED_MASK_CASES = [
    # Personal cues (_ADDR_PERSONAL)
    "I live at 412 Elm Street and the bills doubled.",
    "I live over at 412 Elm Street.",
    "I live on 412 Elm Street.",
    "I reside at 412 Elm Street.",
    "I'm at 412 Elm Street.",
    "I am at 412 Elm Street.",
    "My address is 412 Elm Street.",
    "Home address is 412 Elm Street.",
    "My home address is 412 Elm Street.",
    "My home is at 412 Elm Street.",
    "My house is at 412 Elm Street.",
    "He lives at 412 Elm Street.",
    "Residing at 412 Elm Street.",
    "She resides at 412 Elm Street.",
    "The address of 412 Elm Street came up.",
    "I live at 412 Elm and the bills doubled.",
    "I live at 45 Elm Street said the road floods.",
    "I live at 1200 Oak Ridge Drive said the speaker.",
    # Prepositions (of / at / from / on)
    "John Smith of 412 Elm Street spoke.",
    "Jane Doe from 12 Oak Avenue asked for longer hours.",
    "Jane Doe at 12 Oak Avenue spoke.",
    "The house on 45 Elm Street floods every spring.",
    # Sign-up-sheet form (case-sensitive name + comma + case-insensitive address)
    "Mike Smith, 96 Maple Street",
    "John D., 45 Elm Street.",
    "Mike Smith, 96 maple street.",
    # Bare house-number addresses and caption-split numbers (#2607)
    "The rental is 412 N. Oak Street and it is loud every weekend.",
    "The item is 412 N. Oak Street.",
    "that wishes to address the council? Mr. Foster. Yeah, I'm here for the short-term rental coming up at 160. 60 Brierfield Avenue. And I...",
    # #4602 speaker cases beside public places / businesses
    "At City Hall, Mike Smith, 96 Maple Street, spoke.",
    "At City Hall, Mike Smith of 45 Elm Street spoke against it.",
    "At the library board meeting, Jane Doe from 12 Oak Avenue asked for longer hours.",
    "At the public hearing, Mike Smith of 45 Elm Street spoke.",
    "rezoning 12 Main St from residential to commercial",
    "The meeting will be held at my house at 45 Elm Street.",
    "In the council chambers tonight, Jane Doe at 12 Oak Avenue spoke against the rezoning.",
    "Jane Doe at 12 Oak Avenue near the community center spoke.",
    "At the community center meeting, Mike Smith 45 Elm Street spoke against it.",
    "Speaking at the school board, John Smith at 45 Elm Street. My kids go to school here.",
    "The store traffic is bad says John Smith at 45 Elm Street. We live there.",
    "John Annex, 45 Elm Street",
    # #4621: mask ends at the street suffix; words and punctuation after it stay
    "Mike Smith of 45 Elm Street said the road floods.",
    "Mike Smith of 45 Elm Street. He said the road floods.",
    "Mike Smith of 45 Elm Street, said the road floods.",
    "Mike Smith of 1200 Oak Ridge Drive said the road floods.",
    # Newly synced street suffixes
    "Mike Smith of 12 Oak Ter spoke.",
    "Mike Smith of 12 Oak Trl spoke.",
    "Mike Smith of 12 Oak Loop spoke.",
    "Mike Smith of 12 Oak Run spoke.",
    "Mike Smith of 12 Oak Pike spoke.",
    "Mike Smith of 12 Oak Square spoke.",
    "Mike Smith of 12 Oak Sq spoke.",
    "Mike Smith of 12 Oak Crossing spoke.",
    "Mike Smith of 12 Oak Xing spoke.",
    "Mike Smith of 12 Oak Cove spoke.",
    "Mike Smith of 12 Oak Cv spoke.",
    "Mike Smith of 12 Oak Ridge spoke.",
    "Mike Smith of 12 Oak Point spoke.",
    "Mike Smith of 12 Oak Pt spoke.",
]

# Sibling action-item #4616 (place-word surnames): macro always masks these (fail-closed).
PLACE_WORD_SURNAME_CASES = [
    "Mike Church of 45 Elm Street spoke.",
    "Robert Plant, 45 Elm Street, spoke.",
]

# Neither the macro nor NameRedactor may mask these.
SHARED_KEEP_CASES = [
    "The site is 300 acres on Ridge Road.",
    "They want 20 homes along Mill Creek Road.",
    "Traffic on Route 9 is bad.",
    "however, 20 homes along Mill Creek Road.",
    "my name is on the list and I am happy to be here",
]

# #4420 / #4602 business and meeting-notice addresses: NameRedactor keeps them; the mask-only dbt macro removes them.
API_ONLY_KEEP_CASES = [
    "Special use permit for a convenience store at 1200 Maxham Road was denied.",
    "The liquor license for Main Street Grill, 45 Broad Street, was approved.",
    "Contract with Acme Paving LLC of 300 Industrial Parkway.",
    "The data center would be built at 5100 Commerce Drive.",
    "The regular meeting will be held at City Hall Council Chambers, 2201 University Blvd.",
    "The meeting will be held at 2201 University Blvd.",
    "Public hearing at the Municipal Building, 100 Main Street. Residents are invited to attend.",
    "Meeting location: Annex Building, 714 Greensboro Avenue.",
]

TRAILING_WORD_CASES = [
    ("Mike Smith of 45 Elm Street said the road floods.", f"Mike Smith of {ADDRESS_MASK} said the road floods."),
    ("Mike Smith of 45 Elm Street. He said the road floods.", f"Mike Smith of {ADDRESS_MASK}. He said the road floods."),
    ("Mike Smith of 45 Elm Street, said the road floods.", f"Mike Smith of {ADDRESS_MASK}, said the road floods."),
    ("Mike Smith of 1200 Oak Ridge Drive said the road floods.", f"Mike Smith of {ADDRESS_MASK} said the road floods."),
    ("I live at 412 Elm and the bills doubled.", f"I live at {ADDRESS_MASK} and the bills doubled."),
    ("I live at 45 Elm Street said the road floods.", f"I live at {ADDRESS_MASK} said the road floods."),
    ("I live at 1200 Oak Ridge Drive said the speaker.", f"I live at {ADDRESS_MASK} said the speaker."),
    ("my name is Mary Ann Smith", "my name is Mary S."),
    ("Mr. Smith spoke.", "Mr. S. spoke."),
]


def render_macro_sql(text_expr: str = "txt") -> str:
    env = jinja2.Environment(extensions=["jinja2.ext.do"])
    mod = env.from_string(MACRO_PATH.read_text(encoding="utf-8")).make_module()
    return mod.redact_person_names(text_expr).strip()


def _read_sql_string(sql: str, pos: int) -> tuple[str, int]:
    assert sql[pos] == "'", f"expected SQL string literal at {pos}: {sql[pos:pos + 20]!r}"
    i = pos + 1
    out: list[str] = []
    while i < len(sql):
        if sql[i] == "'":
            if i + 1 < len(sql) and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            return "".join(out), i + 1
        out.append(sql[i])
        i += 1
    raise AssertionError("unterminated SQL string literal")


def extract_regexp_replace_calls(sql: str) -> list[tuple[str, str, str]]:
    """Return (pattern, replacement, flags) from innermost to outermost regexp_replace call."""
    calls: list[tuple[str, str, str]] = []
    # Walk from the closing ')` of each call backwards? Even simpler: parse from the base `coalesce(...)`.
    base = re.search(r"coalesce\([^)]+\)", sql)
    assert base is not None, "expected coalesce(...) inner expression"
    pos = base.end()
    while True:
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        if pos >= len(sql):
            break
        assert sql[pos] == ",", f"expected comma at {pos}: {sql[pos:pos + 20]!r}"
        pos += 1
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        pattern, pos = _read_sql_string(sql, pos)
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        assert sql[pos] == ",", f"expected comma after pattern at {pos}"
        pos += 1
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        repl, pos = _read_sql_string(sql, pos)
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        assert sql[pos] == ",", f"expected comma after replacement at {pos}"
        pos += 1
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        flags, pos = _read_sql_string(sql, pos)
        while pos < len(sql) and sql[pos].isspace():
            pos += 1
        assert sql[pos] == ")", f"expected ')' after flags at {pos}: {sql[pos:pos + 20]!r}"
        pos += 1
        calls.append((pattern, repl, flags))
    assert len(calls) == 6, f"expected 6 regexp_replace calls, got {len(calls)}"
    return calls


def apply_macro_in_python(text: str) -> str:
    out = text
    for pattern, repl, flags in extract_regexp_replace_calls(render_macro_sql()):
        py_pat = pattern.replace(r"\m", r"\b").replace(r"\M", r"\b")
        py_flags = re.IGNORECASE if "i" in flags else 0
        out = re.sub(py_pat, repl, out, flags=py_flags)
    return out


def test_macro_street_suffixes_match_names_py():
    src = MACRO_PATH.read_text(encoding="utf-8")
    m = re.search(r"suffix_words\s*=\s*\[(.*?)\]", src, re.DOTALL)
    assert m is not None
    macro_suffixes = re.findall(r"'([^']+)'", m.group(1))
    py_suffixes = privacy_names.STREET_SUFFIX.removeprefix("(?:").removesuffix(")").split("|")
    # "Alley" counts only with its capital, and the macro reads every suffix in any case: it would blank "vacating an alley"
    # (#5570). The API masks it, where the text is served.
    assert py_suffixes.pop() == "(?-i:Alley)"
    assert macro_suffixes == py_suffixes


def test_macro_regexes_are_postgres_are_safe():
    calls = extract_regexp_replace_calls(render_macro_sql())
    for idx, (pattern, repl, flags) in enumerate(calls):
        assert flags in ("g", "gi"), f"call {idx}: unexpected flags {flags!r}"
        assert r"\b" not in pattern and r"\B" not in pattern, f"call {idx}: use \\m/\\M, not \\b/\\B"
        assert "(?<=" not in pattern and "(?<!" not in pattern, f"call {idx}: lookbehind unsupported in Postgres ARE"
        assert not re.search(r"\(\?[icsmx-]+:", pattern), f"call {idx}: scoped inline flag unsupported in Postgres ARE"
        # Must compile cleanly once \m/\M are translated to \b.
        compiled = re.compile(pattern.replace(r"\m", r"\b").replace(r"\M", r"\b"), re.IGNORECASE if "i" in flags else 0)
        for backref in re.findall(r"\\([1-9])", repl):
            assert int(backref) <= compiled.groups, f"call {idx}: backref \\{backref} exceeds {compiled.groups} groups"


def test_personal_cue_fallback_cannot_swallow_street_suffix_in_longest_match_mode():
    """Postgres ARE picks the longest alternation match (not leftmost-first like Python re)."""
    pattern, _repl, _flags = extract_regexp_replace_calls(render_macro_sql())[0]
    py_pat = pattern.replace(r"\m", r"\b").replace(r"\M", r"\b")
    # Extract the two alternatives inside the trailing (?:num_addr|fallback) group by verifying no suffix word
    # appears after the address inside a match.
    for text in (
        "I live at 45 Elm Street said the road floods.",
        "I live at 1200 Oak Ridge Drive said the speaker.",
    ):
        # Split the top-level alternation inside the last (?:...|...) group.
        marker = "address\\s+of)[,:]?\\s+)(?:"
        i = py_pat.index(marker) + len(marker)
        prefix = py_pat[:i - 3]  # ends right after cue group
        alts = py_pat[i:-1]
        depth = 0
        split_at = None
        for k, ch in enumerate(alts):
            if ch == "(" and (k == 0 or alts[k - 1] != "\\"):
                depth += 1
            elif ch == ")" and (k == 0 or alts[k - 1] != "\\"):
                depth -= 1
            elif ch == "|" and depth == 0:
                split_at = k
                break
        assert split_at is not None
        alt1, alt2 = alts[:split_at], alts[split_at + 1:]
        m1 = re.search(prefix + alt1, text, re.I)
        m2 = re.search(prefix + alt2, text, re.I)
        assert m1 is not None
        if m2 is not None:
            assert len(m2.group(0)) <= len(m1.group(0)), (
                f"Postgres longest-match would pick fallback {m2.group(0)!r} over {m1.group(0)!r}"
            )


@pytest.mark.parametrize("text", SHARED_MASK_CASES)
def test_shared_mask_cases_match_api(text: str):
    api_out = REDACTOR.redact(text)
    macro_out = apply_macro_in_python(text)
    assert ADDRESS_MASK in api_out, f"API missed address: {text!r} -> {api_out!r}"
    assert ADDRESS_MASK in macro_out, f"macro missed address: {text!r} -> {macro_out!r}"
    assert "Elm Street" not in macro_out and "Maple Street" not in macro_out and "Oak Avenue" not in macro_out
    assert "Brierfield" not in macro_out and "160" not in macro_out and "412" not in macro_out


@pytest.mark.parametrize("text", PLACE_WORD_SURNAME_CASES)
def test_place_word_surname_cases_are_masked_by_macro(text: str):
    macro_out = apply_macro_in_python(text)
    assert ADDRESS_MASK in macro_out, f"macro missed address: {text!r} -> {macro_out!r}"
    assert "Elm Street" not in macro_out


@pytest.mark.parametrize("text", SHARED_KEEP_CASES)
def test_shared_keep_cases_match_api(text: str):
    assert REDACTOR.redact(text) == text
    assert apply_macro_in_python(text) == text


@pytest.mark.parametrize("text", API_ONLY_KEEP_CASES)
def test_api_keeps_business_and_notice_addresses_while_macro_fails_closed(text: str):
    assert ADDRESS_MASK not in REDACTOR.redact(text)
    assert ADDRESS_MASK in apply_macro_in_python(text)


@pytest.mark.parametrize("text,expected", TRAILING_WORD_CASES)
def test_trailing_words_and_name_rules(text: str, expected: str):
    assert apply_macro_in_python(text) == expected
