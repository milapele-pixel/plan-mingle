"""Pārbauda īsto HTTP savienojumu ar jau palaistu demonstrācijas serveri."""
import asyncio
import json
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def check(url):
    # Atveram tieši to adresi, kuru vēlāk saņems Claude.
    async with streamable_http_client(url) as (read, write, _):
        async with ClientSession(read, write) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            names = {tool.name for tool in tools}
            assert names == {"get_event_status", "find_best_dates", "get_voting_results"}
            assert all(tool.annotations.readOnlyHint for tool in tools)

            # Pārbaudām katru rīku un gadījumu, kad pasākuma nav.
            for name in sorted(names):
                for event in ("Meiteņu vakars", "Sestdienas brančs", 2147483647):
                    answer = await client.call_tool(name, {"event": event})
                    assert not answer.isError
                    # MCP var nodot atbildi arī kā JSON tekstu.
                    data = answer.structuredContent or json.loads(answer.content[0].text)
                    if isinstance(event, int):
                        assert "nav atrasts" in data["error"].lower()
                    else:
                        assert data["title"] == event
                    assert not any(key in str(data) for key in ("pin_hash", "liked", "note"))
                    print(name, event, "OK")


if __name__ == "__main__":
    address = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"
    asyncio.run(check(address))
