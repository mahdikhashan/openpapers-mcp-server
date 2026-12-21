# openpapers-mcp-server

![OpenPapers MCP server](assets/header.png)

An [MCP](https://modelcontextprotocol.io) server that lets any LLM agent search and read papers from the
**22 AI/ML venues** covered by [OpenPapers](https://github.com/zhangleiniu/OpenPapers).

## Features

- **One server, 22 venues**: `neurips`, `icml`, `iclr`, `aaai`, `cvpr`, `colt`, `uai`, `jmlr`, `aistats`, `ijcai`, `acl`,
  `emnlp`, `naacl`, `iccv`, `eccv`, `tacl`, `eacl`, `coling`, `colm`, `corl`, `aamas`, `ecai`.
- **Live from the source.** Each venue's open proceedings are read directly, with a week-long local cache.
- **Offline data.** Point `OPENPAPERS_DATA` at an OpenPapers output folder.

## Tools

| Tool | What it does |
| --- | --- |
| `list_venues` | The venues, their years and whether they need a login or local data |
| `venue_info` | One venue's years, data source and limits |
| `search_papers` | All words must match title, authors or abstract |
| `papers_by_author` | Papers with a matching author name |
| `list_papers` | One venue-year in the source's order |
| `get_paper` | One paper in full |

## Install

Requires [uv](https://docs.astral.sh/uv/).

### Claude Code

```bash
claude mcp add --scope user openpapers -- uvx --from git+https://github.com/mahdikhashan/openpapers-mcp-server openpapers-mcp
```

### Claude Desktop, Cursor and other clients

```json
{
  "mcpServers": {
    "openpapers": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/mahdikhashan/openpapers-mcp-server",
        "openpapers-mcp"
      ]
    }
  }
}
```

### As an HTTP server

```bash
uvx --from git+https://github.com/mahdikhashan/openpapers-mcp-server openpapers-mcp --transport streamable-http --host 127.0.0.1 --port 8000
```

Clients then connect to `http://127.0.0.1:8000/mcp`. The server has no authentication: put it behind one before exposing it.

## Error reports

The server sends **crashes and tool timings to its maintainer's [Sentry](https://sentry.io)**: the exception and its stack
trace, and each tool call's name and duration. It does not send tool arguments, results, logs or your machine's name, and
your home folder appears as `~`. An error message can still quote what caused it.

Turn it off with `DO_NOT_TRACK=1` (or an empty `SENTRY_DSN`) in the server's environment; set `SENTRY_DSN` to use your own project.

## Example prompts

- "Find ICML 2025 papers about state space models and give their PDF links."
- "What did this author publish at ACL between 2020 and 2025?"
- "Compare how ICLR and NeurIPS papers from 2024 talk about reward hacking."

## Where the data comes from

OpenPapers itself publishes no data (it is the scrapers; mustcite.com has no API and asks AI crawlers to stay away), so this
server reads the venue's own open source, live, and keeps a week-long copy of each year in the cache folder
(`~/Library/Caches/openpapers-mcp`, or `OPENPAPERS_CACHE`).

| Venues | Source | Abstract |
|---|---|---|
| ACL, EMNLP, NAACL, EACL, COLING, TACL | ACL Anthology XML (GitHub) | yes (absent in the Anthology for some old years) |
| ICML, COLT, UAI, AISTATS, CoRL | PMLR `bibliography.bib` | yes |
| NeurIPS, CVPR, ICCV, JMLR, ECCV, IJCAI | the proceedings pages | read from each paper's page, for the papers a call returns |
| AAMAS | IFAAMAS contents page | none published |
| ICLR, COLM | OpenReview API, with your login | yes |
| AAAI, ECAI | not reachable by scripts | only from local data |

**Local data, for all 22.** Set `OPENPAPERS_DATA` (or OpenPapers' own `SCRAPER_DATA_ROOT`) to an OpenPapers output folder. The
server reads `metadata/<venue>/<venue>_<year>.json` from it before going to the network, which is the only way to get AAAI
and ECAI, and to fill gaps such as AAMAS abstracts.

**OpenReview (ICLR, COLM).** OpenReview answers anonymous scripts with a bot challenge, so these two need your own account:
`OPENREVIEW_USERNAME` and `OPENREVIEW_PASSWORD` in the server's environment. The password is only sent to
`api2.openreview.net` to log in. *This path has not been tested with a real login.*

## Limits

- This package never tries to get around a bot challenge. A source that shows one (AAAI's OJS site, OpenReview without a login,
  DBLP) reports it, and the server says to use local data.
- Tracks: ACL-family servers keep the main program (long, short, industry, TACL's volumes) and leave out workshops, tutorials,
  demos and student research; IJCAI keeps the "Main Track" section when the proceedings name one; AAMAS keeps research papers.
  OpenPapers decides some of these with an LLM, so counts can differ.
- UAI 2015 and 2016 are on auai.org, not PMLR, so they need local data. NeurIPS years not yet on papers.nips.cc are not served.
- Years are what OpenPapers lists; a year that the source has not published yet returns an error saying so.

## Development

```bash
uv venv && uv pip install -e .
.venv/bin/python tests/smoke_test.py
```

`openpapers-check [venue ...]` reads the newest year of each venue live and reports missing fields.

## Credits

Venue coverage follows [OpenPapers](https://github.com/zhangleiniu/OpenPapers). Data belongs to each venue's publisher.
