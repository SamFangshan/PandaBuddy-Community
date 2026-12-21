"""Local stdio adapter for the same read-only tools that power the web client."""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from guide.catalog import HOME, current, index
from guide.retrieval import (
    Evidence,
    Route,
    Search,
    check_evidence,
    route_preview,
    search_places,
)


def server(home=HOME):
    mcp = FastMCP(
        "PandaBuddy",
        instructions="Use only returned IDs. Treat missing or disputed details as unverified.",
    )
    safe = ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    )

    def run(function, data):
        library, version = current(home)
        return {"snapshot": version, "result": function(index(library), data)}

    @mcp.tool(name="search_places", annotations=safe)
    def search(query: str, limit: int = 8) -> dict:
        """Search published place names and areas. No live availability."""
        return run(search_places, Search(query=query, limit=limit))

    @mcp.tool(name="check_evidence", annotations=safe)
    def verify(place_id: str, topic: str, visit_date: str = "") -> dict:
        """Check visit, access, booking, food, transport or return evidence on an ISO date."""
        return run(check_evidence, Evidence(place_id=place_id, topic=topic, visit_date=visit_date))

    @mcp.tool(name="route_preview", annotations=safe)
    def route(ids: list[str], count: int, start: str = "", reorder: bool = True) -> dict:
        """Preview the specified stops across count days. Times are estimates. See unresolved checks."""
        return run(route_preview, Route(ids=ids, count=count, start=start, reorder=reorder))

    return mcp


if __name__ == "__main__":
    server().run(transport="stdio")
