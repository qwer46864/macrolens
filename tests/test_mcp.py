import asyncio
import demo
from comparison import Research
from transport_mcp import connect


def test_stdio(tmp_path):
    db = tmp_path / "frozen.db"
    demo.seed(db)
    data = Research(db, True)

    async def check():
        async with connect(data) as call:
            snap = await call("get_snapshot", cutoff=str(demo.END))
            assert snap == data.get_snapshot(str(demo.END))
            diff = await call("compare_periods", start=str(demo.START), end=str(demo.END))
            ids = diff["changes"][0]["evidence"]
            assert await call("get_evidence", evidence_ids=ids) == data.get_evidence(ids)
    asyncio.run(check())
