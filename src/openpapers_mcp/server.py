"""MCP server for the venues OpenPapers covers: one server, the venue is an argument."""
from __future__ import annotations

import argparse
from functools import lru_cache

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import cache, telemetry
from .engine import Engine, view
from .http import SourceError
from .sources import local
from .venues import VENUES

FIELDS = "id, title, authors, abstract, venue, year, doi (null when the source has none), url (the paper page), pdf_url"
MAX_YEARS = 8  # a search without a year reads at most this many years
HOW = {
    "anthology": "the ACL Anthology",
    "pmlr": "proceedings.mlr.press (PMLR)",
    "openreview": "OpenReview, with your own login (OPENREVIEW_USERNAME, OPENREVIEW_PASSWORD)",
    "local": "your local OpenPapers data (OPENPAPERS_DATA); there is no open source this server can read",
}

telemetry.init()  # before the server is made, so its tools are instrumented

mcp = MCPServer(
    "openpapers",
    version="0.1.0",
    instructions=(
        f"Papers of {len(VENUES)} AI/ML venues. Every tool but list_venues takes a venue key: {', '.join(VENUES)}. "
        "Start with list_venues or venue_info, then search_papers or list_papers; get_paper returns one paper in full. "
        f"Papers have: {FIELDS}. Cite papers with their url (or doi)."
    ),
)


def _venue(key: str):
    try:
        return VENUES[key.strip().lower()]
    except KeyError:
        raise ToolError(f"Unknown venue '{key}'. Venues: {', '.join(VENUES)}.") from None


@lru_cache(maxsize=None)
def _engine(key: str) -> Engine:
    return Engine(VENUES[key])


def _run(fn):
    try:
        return fn()
    except SourceError as e:
        raise ToolError(str(e)) from None


def _span(engine: Engine, year: int | None, from_year: int | None, to_year: int | None) -> list[int]:
    known = engine.years()
    if year:
        return [year]
    if from_year or to_year:
        lo, hi = from_year or known[0], to_year or known[-1]
        return [y for y in known if lo <= y <= hi][-MAX_YEARS:]
    return [engine.latest()]


@mcp.tool()
def list_venues() -> dict:
    """The venues this server covers, with their key, name and first and last year."""
    return {"venues": [{"venue": v.key, "name": v.full_name, "from": v.years[0], "to": v.years[-1], "needs_login": v.login,
                        "local_data_only": v.source == "local"} for v in VENUES.values()]}


@mcp.tool()
def venue_info(venue: str) -> dict:
    """One venue: the years covered, where the data comes from, and any limits."""
    v = _venue(venue)
    return {"venue": v.name, "name": v.full_name, "years": _engine(v.key).years(), "local_years": local.years(v),
            "source": HOW.get(v.source, "the venue's own proceedings pages"),
            "abstracts": "read from each paper's page for the papers a call returns" if v.lazy else
            ("none published" if v.key == "aamas" else "included"), "note": v.note or None, "cache": str(cache.cache_dir())}


@mcp.tool()
def search_papers(venue: str, query: str = "", year: int | None = None, from_year: int | None = None,
                  to_year: int | None = None, author: str | None = None, limit: int = 10) -> dict:
    """Search one venue by words in the title, authors or abstract (all words must match), best matches first.
    Give `year`, or `from_year`/`to_year` (at most 8 years are read), else the latest year is searched. `author` keeps
    papers with a matching author name. Abstracts in results are cut at 600 characters; use get_paper for all of it."""
    v = _venue(venue)
    engine = _engine(v.key)

    def go():
        years = _span(engine, year, from_year, to_year)
        hits, total = engine.search(query, years, author, max(1, min(limit, 50)))
        engine.fill_abstracts(hits)
        return {"venue": v.name, "searched_years": years, "total_matches": total, "papers": [view(p) for p in hits]}
    return _run(go)


@mcp.tool()
def papers_by_author(venue: str, author: str, year: int | None = None, from_year: int | None = None,
                     to_year: int | None = None, limit: int = 20) -> dict:
    """A venue's papers with an author whose name contains `author` (same years rules as search_papers)."""
    return search_papers(venue, "", year, from_year, to_year, author, limit)


@mcp.tool()
def list_papers(venue: str, year: int | None = None, offset: int = 0, limit: int = 25) -> dict:
    """The papers of one venue-year in the source's order, `limit` (at most 50) at a time from `offset`."""
    v = _venue(venue)
    engine = _engine(v.key)

    def go():
        y = year or engine.latest()
        papers = engine.papers(y)
        start = max(0, offset)
        page = papers[start:start + max(1, min(limit, 50))]
        engine.fill_abstracts(page)
        return {"venue": v.name, "year": y, "total": len(papers), "offset": start, "papers": [view(p) for p in page]}
    return _run(go)


@mcp.tool()
def get_paper(paper_id: str) -> dict:
    """One paper in full by its id (venue:year:source-id), as returned by the other tools."""
    parts = paper_id.split(":", 2)
    if len(parts) != 3 or parts[0] not in VENUES or not parts[1].isdigit():
        raise ToolError(f"'{paper_id}' is not a paper id (they look like icml:2023:<id>).")
    engine = _engine(parts[0])

    def go():
        for p in engine.papers(int(parts[1])):
            if p["id"] == paper_id:
                engine.fill_abstracts([p])
                return view(p, full=True)
        raise SourceError(f"No paper {paper_id}.")
    return _run(go)


telemetry.watch(mcp)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=["stdio", "sse", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.transport == "stdio":
        mcp.run()
    else:
        mcp.run(transport=args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
