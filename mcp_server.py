"""Run with python -m mcp_server <frozen SQLite file> [--demo]."""
import argparse
from pathlib import Path
from mcp.server.fastmcp import FastMCP

from comparison import Research


def serve(db: Path, synthetic: bool):
    data = Research(db, synthetic)
    server = FastMCP("MacroLens", log_level="WARNING")

    @server.tool()
    def get_snapshot(cutoff: str) -> dict[str, object]:
        """Read the six risk signals as of an ISO observation date."""
        return data.get_snapshot(cutoff)

    @server.tool()
    def compare_periods(start: str, end: str) -> dict[str, object]:
        """Compare two ISO dates using the same eligible indicators."""
        return data.compare_periods(start, end)

    @server.tool()
    def get_evidence(evidence_ids: list[str]) -> dict[str, object]:
        """Read up to 12 observation records for this snapshot."""
        return data.get_evidence(evidence_ids)

    server.run(transport="stdio")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("db", type=Path)
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    serve(args.db, args.demo)
