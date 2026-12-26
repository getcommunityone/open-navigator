"""GET /api/research (#4762): the academic research CommunityOne uses or cites, for the /research page.

Reads ``public.research_work``, ``public.research_author``, ``public.research_work_author`` and
``public.research_work_use``. Every title, author list, year, venue and DOI there was checked against Crossref, DataCite,
OpenAlex or the publisher's own page; nothing is filled in here. The citation (BibTeX) is built from those same fields,
so it can never disagree with what the page shows.

* ``year`` goes on the wire as a string (CLAUDE.md, "Calendar Years").
* While the tables aren't published yet, the answer is ``{available: false, works: []}``, never a made-up list.

Decision record: ``web_docs/docs/development/research-and-partners.md``.
"""

from __future__ import annotations

import re
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api/research", tags=["research"])
tracer = trace.get_tracer(__name__)

#: Works, newest first; an ongoing project (no year) last, then by title.
_WORKS_SQL = """
    SELECT research_work_id, title, work_type, year, venue, doi, url, license
    FROM research_work
    ORDER BY year DESC NULLS LAST, title
"""

_AUTHORS_SQL = """
    SELECT wa.research_work_id, a.research_author_id, a.display_name, a.orcid, wa.author_role
    FROM research_work_author AS wa
    JOIN research_author AS a ON a.research_author_id = wa.research_author_id
    ORDER BY wa.research_work_id, wa.author_order
"""

_USES_SQL = """
    SELECT research_work_id, use_kind, how_we_use, used_on_path
    FROM research_work_use
    ORDER BY research_work_id, research_work_use_id
"""


class ResearchAuthor(BaseModel):
    research_author_id: str
    display_name: str
    orcid: str | None = Field(None, description="ORCID iD, set only once the author has verified; else null.")
    author_role: Literal["author", "founder"]


class ResearchUse(BaseModel):
    use_kind: Literal["data", "method", "cited"]
    how_we_use: str
    used_on_path: str | None = Field(None, description="A public site route where the use shows; null when none.")


class ResearchWork(BaseModel):
    research_work_id: str
    title: str
    work_type: Literal["paper", "dataset", "codebook", "research_group"]
    year: str | None = Field(None, description="Calendar year as a string; null for an ongoing project.")
    venue: str | None = None
    doi: str | None = None
    url: str
    license: str | None = None
    bibtex: str = Field(..., description="A BibTeX entry built from the fields above.")
    authors: list[ResearchAuthor] = []
    uses: list[ResearchUse] = []


class ResearchCatalogue(BaseModel):
    available: bool = True
    works: list[ResearchWork] = []


def _bib_escape(value: str) -> str:
    """Keep a field value inside its braces: drop braces and backslashes, which would end or break it."""
    return re.sub(r"[{}\\]", "", value)


def bibtex_entry(work: dict[str, Any], authors: list[dict[str, Any]]) -> str:
    """A ``@misc`` BibTeX entry from the checked fields only; the key is the work's own id, so it is stable.

    ``@misc`` with ``howpublished`` fits a journal article, a proceedings paper, a working paper and a dataset alike, so
    the entry never calls a conference paper a journal article. A research group is credited by its own name (double
    braces keep it whole); its founders are not its authors.
    """
    fields: list[tuple[str, str]] = [("title", "{" + _bib_escape(work["title"]) + "}")]
    names = [_bib_escape(a["display_name"]) for a in authors if a.get("author_role") == "author"]
    if names:
        fields.append(("author", "{" + " and ".join(names) + "}"))
    elif work.get("work_type") == "research_group":
        fields.append(("author", "{{" + _bib_escape(work["title"]) + "}}"))
    if work.get("year") is not None:
        fields.append(("year", "{" + str(work["year"]) + "}"))
    if work.get("venue"):
        fields.append(("howpublished", "{" + _bib_escape(work["venue"]) + "}"))
    if work.get("doi"):
        fields.append(("doi", "{" + _bib_escape(work["doi"]) + "}"))
    fields.append(("url", "{" + _bib_escape(work["url"]) + "}"))
    if work.get("license"):
        fields.append(("note", "{License: " + _bib_escape(work["license"]) + "}"))
    body = ",\n".join(f"  {k} = {v}" for k, v in fields)
    return f"@misc{{{work['research_work_id']},\n{body}\n}}"


@router.get("", response_model=ResearchCatalogue)
async def research_catalogue() -> ResearchCatalogue:
    with tracer.start_as_current_span("research-catalogue") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                works = await conn.fetch(_WORKS_SQL)
                authors = await conn.fetch(_AUTHORS_SQL)
                uses = await conn.fetch(_USES_SQL)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("research catalogue: tables not published yet ({})", e)
            return ResearchCatalogue(available=False)
        except Exception as exc:
            logger.error("research catalogue failed: {}", exc)
            raise HTTPException(status_code=503, detail="The research list is unavailable right now.") from exc

        by_work_authors: dict[str, list[dict[str, Any]]] = {}
        for a in authors:
            by_work_authors.setdefault(a["research_work_id"], []).append(dict(a))
        by_work_uses: dict[str, list[ResearchUse]] = {}
        for u in uses:
            by_work_uses.setdefault(u["research_work_id"], []).append(
                ResearchUse(use_kind=u["use_kind"], how_we_use=u["how_we_use"], used_on_path=u["used_on_path"])
            )

        out: list[ResearchWork] = []
        for w in works:
            wd = dict(w)
            wid = wd["research_work_id"]
            wauthors = by_work_authors.get(wid, [])
            out.append(
                ResearchWork(
                    research_work_id=wid,
                    title=wd["title"],
                    work_type=wd["work_type"],
                    year=str(wd["year"]) if wd.get("year") is not None else None,
                    venue=wd.get("venue"),
                    doi=wd.get("doi"),
                    url=wd["url"],
                    license=wd.get("license"),
                    bibtex=bibtex_entry(wd, wauthors),
                    authors=[
                        ResearchAuthor(
                            research_author_id=a["research_author_id"],
                            display_name=a["display_name"],
                            orcid=a.get("orcid"),
                            author_role=a["author_role"],
                        )
                        for a in wauthors
                    ],
                    uses=by_work_uses.get(wid, []),
                )
            )
        span.set_attribute("research.works", len(out))
        return ResearchCatalogue(works=out)
