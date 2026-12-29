"""The ordinary words the name redactor tells a surname from (#5570), and the command that rebuilds the list.

"Kelly" ends like "monthly" and "Fleming" ends like "planning", so an ending can't say which one is a name. Our own edited
text can: an ordinary word is one that decision headlines, agenda items and meeting summaries also write in lower case. The
list is those words, seen in at least 3 texts. A few are names as well ("mark", "rose"), but nothing in it says who anyone is
or where a word came from, so it is safe to keep in the repository.

Left out, so that a name isn't taken for a word: one that is a surname at least as often as it is a word (King, Manning,
Johnson), and a first name, or a surname under 4 letters (Le, Ho), seldom written in lower case. Surnames are counted among
officials only (``public.contact_official``), never among residents.

Rebuild from the local warehouse (reads ``OPEN_NAVIGATOR_DATABASE_URL``, and refuses a database on another machine)::

    python -m core_lib.privacy.ordinary_words --write
"""

from __future__ import annotations

import argparse
import os
import re
import textwrap
from collections import Counter
from collections.abc import Iterable, Mapping
from functools import lru_cache
from pathlib import Path

from core_lib.privacy.given_names import given_names

DATA_FILE = Path(__file__).with_name("_ordinary_words_data.py")
MIN_TEXTS = 3
# A first name, or a very short surname, in lower case in fewer texts than this is a slip or a piece of a word ("kelly", "ho").
MIN_TEXTS_NAME = 50
SHORT_SURNAME = 3
# A longer text may have been cut in the middle of its last word ("approved le").
MAX_WHOLE_TEXT = 150

# Words that are surnames too, and hardly ever follow a first name as a word: "Pat Early asked", "Pat Loving spoke". And Doe, the surname our
# examples use.
SURNAMES_TOO = frozenset(["blessing", "bowling", "doe", "early", "freed", "lively", "loving", "sing", "speed", "wing"])

TEXT_SQL = """
select headline from public.event_decision where headline is not null
union all select headline from public.event_topic where headline is not null
union all select title from public.meeting_decision_item where title is not null
union all select left(title, 400) from public.legislative_item where title is not null
union all select summary from (
    select left(summary, 1500) as summary from public.meeting_openpublica where summary is not null
    order by md5(summary) limit 15000
) as s
"""
SURNAME_SQL = """
select lower(substring(btrim(full_name) from '([A-Za-z]{2,})(?:,?\\s+(?:Jr|Sr|II|III|IV)\\.?)?$')) as surname, count(*)
from public.contact_official
group by 1
"""
# Explicit or offensive words: the list doesn't need them.
_LEFT_OUT = re.compile(r"(?:erotic|genocid|gyps|molest|nud[ei]|pedophil|porn|rape|retard|stripper|suicid)")
_PREFIXES = frozenset(["anti", "co", "de", "mid", "multi", "non", "post", "pre", "re", "self", "semi", "sub", "un"])
# Not in an email address, a link or a file name, and not what follows a hyphen or an apostrophe.
_LOWER_WORD = re.compile(r"(?<![\w'’\-.@/])[a-z]{2,}(?![\w@/]|\.\w)")
_LAST_WORD = re.compile(r"[\w'’\-]+$")
_CUT_WORD = re.compile(r"[\w'’\-]+\s*(?:…|\.{3})\s*$")
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


@lru_cache(maxsize=1)
def ordinary_words() -> frozenset[str]:
    """The stored list, lower-case."""
    from core_lib.privacy._ordinary_words_data import ORDINARY_WORDS

    return frozenset(ORDINARY_WORDS.split())


def is_ordinary(word: str) -> bool:
    """Whether ``word`` (lower-case) is an ordinary word. A hyphenated one is when all its parts are ("drive-thru"), or when
    it starts like one ("re-sanding"); "smith-reed" is a surname."""
    words = ordinary_words()
    parts = [part for part in word.split("-") if part]
    return all(part in words for part in parts) or (len(parts) > 1 and parts[0] in _PREFIXES)


def count_words(texts: Iterable[str]) -> Counter[str]:
    """In how many of ``texts`` each word is written in lower case. A word that a text was cut in isn't counted."""
    seen: Counter[str] = Counter()
    for text in texts:
        if text.rstrip().endswith(("…", "...")):
            text = _CUT_WORD.sub("", text)
        elif len(text) > MAX_WHOLE_TEXT:
            text = _LAST_WORD.sub("", text)
        seen.update(set(_LOWER_WORD.findall(text)))
    return seen


def choose(seen: Mapping[str, int], surnames: Mapping[str, int]) -> list[str]:
    """The words to keep: common enough, and more often a word than a name."""
    first_names = given_names()

    def is_word(w: str, n: int) -> bool:
        a_name = w in first_names or (len(w) <= SHORT_SURNAME and w in surnames)
        if n < (MIN_TEXTS_NAME if a_name else MIN_TEXTS) or w in SURNAMES_TOO or _LEFT_OUT.match(w):
            return False
        return surnames.get(w, 0) < n

    return sorted(w for w, n in seen.items() if is_word(w, n))


def check_local(url: str) -> None:
    """Stop unless ``url`` is a database on this machine."""
    from sqlalchemy.engine import make_url

    host = make_url(url).host
    if host not in _LOCAL_HOSTS:
        raise SystemExit("refusing to read a database on another machine: run against the local warehouse")


def render(words: list[str]) -> str:
    body = textwrap.fill(" ".join(words), width=116)
    return (
        '"""Generated by ``python -m core_lib.privacy.ordinary_words --write`` (#5570). Do not edit by hand."""\n\n'
        'ORDINARY_WORDS = """\n' + body + '\n"""\n'
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="Rewrite the stored list (default: print a count).")
    args = parser.parse_args(argv)
    from sqlalchemy import create_engine, text

    url = os.environ.get("OPEN_NAVIGATOR_DATABASE_URL")
    if not url:
        raise SystemExit("OPEN_NAVIGATOR_DATABASE_URL is not set")
    check_local(url)
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg2://", 1) if url.startswith("postgresql://") else url)
    with engine.connect() as conn:
        conn.execute(text("set statement_timeout = '300s'"))
        seen = count_words(r[0] for r in conn.execute(text(TEXT_SQL)))
        surnames = {r[0]: r[1] for r in conn.execute(text(SURNAME_SQL.replace("(?:", "(?\\:"))) if r[0]}
    words = choose(seen, surnames)
    print(f"{len(words):,} ordinary words of {len(seen):,} seen; {len(surnames):,} officials' surnames")
    if args.write:
        DATA_FILE.write_text(render(words), encoding="utf-8")
        print(f"wrote {DATA_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
