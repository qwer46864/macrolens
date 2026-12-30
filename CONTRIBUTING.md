# Contributing to MacroLens

For a reproducible report, start with a synthetic scenario. Include the two selected dates, question, expected outcome, actual outcome, Python version and operating system. For local-model reports add the model tag. Remove credentials, private paths, personal questions and vendor data before sharing logs or screenshots.

## Development

Use Python 3.12 and the full `requirements.txt`. Run these from the repository root.

```sh
python -m pytest -q
python -m evals.run
```

The first command exercises the dashboard, scoring, time windows, exports, failure handling and the stdio MCP contract. The second evaluates the fixed synthetic cases. Local runs write into ignored `evals/local/`. Keep published measurements under `evals/reports/` unchanged unless submitting a documented benchmark update.

## Where to make a change

- **New period syntax** belongs in `periods.py`. Include a month-end test and an invalid input.
- **Indicator rules** live in `signals/` with weights and cutoffs in `config.py`. Test the threshold itself, missing history, stale values and a comparison where only one period is eligible.
- **Tools and routing** live in `analysis.py`, `mcp_server.py` and `transport_mcp.py`. Keep the server read-only. Add an example that fails before your change and passes afterwards.
- **User interface** changes should work with both synthetic scenarios and in a narrow viewport. Include screenshots taken with sample data.

Keep pull requests focused. Describe the behavior change, the checks run and any remaining limitations. No external services are needed for the default suite.
