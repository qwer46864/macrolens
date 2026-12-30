import sys
from contextlib import asynccontextmanager
from pathlib import Path


@asynccontextmanager
async def connect(data):
    from agentscope.mcp import StdIOStatefulClient

    client = StdIOStatefulClient(
        "MacroLens", sys.executable,
        ["-m", "mcp_server", str(data.path.resolve())] + (["--demo"] if data.synthetic else []),
        cwd=str(Path(__file__).resolve().parent), env={"PYTHON_DOTENV_DISABLED": "1"})
    await client.connect()
    try:
        names = {item.name for item in await client.list_tools()}
        if names != {"get_snapshot", "compare_periods", "get_evidence"}:
            raise RuntimeError("MCP tools do not match the expected contract")
        async def call(name, **kwargs):
            fn = await client.get_callable_function(name, wrap_tool_result=False, execution_timeout=8)
            result = await fn(**kwargs)
            if result.isError or not result.structuredContent:
                raise ValueError("MCP returned no structured result")
            return result.structuredContent
        yield call
    finally:
        await client.close(ignore_errors=False)
