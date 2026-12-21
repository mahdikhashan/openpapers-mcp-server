"""End-to-end check: start the server over stdio against local fixtures (no network)."""
import asyncio
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

def fixtures():
    data = tempfile.mkdtemp()
    os.makedirs(os.path.join(data, "metadata", "aaai"))
    with open(os.path.join(data, "metadata", "aaai", "aaai_2025.json"), "w") as f:
        json.dump([{"id": "1", "title": "Agent memory", "authors": ["J Doe"], "abstract": "We study memory.", "year": 2025,
                    "url": "https://example.org/1"}], f)
    return {"OPENPAPERS_DATA": data, "OPENPAPERS_CACHE": tempfile.mkdtemp()}


async def check(call):
    assert len((await call("list_venues"))["venues"]) == 22
    hit = (await call("search_papers", venue="aaai", query="memory", year=2025))["papers"][0]
    assert (await call("get_paper", paper_id=hit["id"]))["title"] == "Agent memory"


async def main() -> None:
    env = fixtures()
    params = StdioServerParameters(command=sys.executable, args=["-m", "openpapers_mcp.server"], env={**os.environ, **env, "DO_NOT_TRACK": "1"})
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = [t.name for t in (await s.list_tools()).tools]
        assert set(['list_venues', 'search_papers', 'get_paper']) <= set(tools), tools

        async def call(tool, **kw):
            res = await s.call_tool(tool, kw)
            assert not res.is_error, res
            if res.structured_content is not None:
                sc = res.structured_content
                return sc["result"] if set(sc) == {"result"} else sc
            return json.loads(res.content[0].text)

        await check(call)
    print("ok")


asyncio.run(main())
