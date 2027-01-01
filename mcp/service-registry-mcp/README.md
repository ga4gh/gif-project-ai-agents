# Service Registry MCP (example)

An MCP server wrapping the [GA4GH Service Registry API](https://github.com/ga4gh/ga4gh-service-registry/blob/develop/service-registry.yaml), built for the `ws:mcp-tools` workstream (see issue [#1](https://github.com/ga4gh/gif-project-ai-agents/issues/1) and its sub-issues).

## Scope

This is a deliberately minimal first pass, covering exactly:

- [#3](https://github.com/ga4gh/gif-project-ai-agents/issues/3) — a Service Registry MCP example lives under `mcp/`.
- [#4](https://github.com/ga4gh/gif-project-ai-agents/issues/4) — a sample request and response payload (see [`samples/`](samples/)).
- [#5](https://github.com/ga4gh/gif-project-ai-agents/issues/5) — every tool response includes all seven top-level envelope fields below.
- [#6](https://github.com/ga4gh/gif-project-ai-agents/issues/6) — `errors` uses a array of objects with keys (`type`, `code`, `message`, `retryable`, (optional) `details`).

Each field is intentionally simple here — one `allow`/`deny` decision, no retries, no caller/telemetry provenance. Elaborating any one of them further is tracked in separate follow-up issues: richer policy reasoning ([#7](https://github.com/ga4gh/gif-project-ai-agents/issues/7)), trace/timing/retries ([#8](https://github.com/ga4gh/gif-project-ai-agents/issues/8)), source detail ([#9](https://github.com/ga4gh/gif-project-ai-agents/issues/9)), provenance elements ([#10](https://github.com/ga4gh/gif-project-ai-agents/issues/10)), and benchmark conditionality ([#11](https://github.com/ga4gh/gif-project-ai-agents/issues/11)).

## The response envelope

Every tool returns a single JSON string (so it survives as plain MCP tool output) with these seven top-level fields:

| Field | Purpose |
| --- | --- |
| `data` | The normalized payload — the thing the caller actually asked for. `null` on failure. |
| `source` | The requested upstream endpoint and its registry API specification version from `/service-info` → `type.version` (not the top-level service implementation `version`). |
| `trace` | `request_id` and start/end timestamps + duration. |
| `policy` | `allow` or `deny`, plus a machine-readable `reason.code` and a human-readable `reason.message`. |
| `errors` | Array of objects with keys : `type`, `code`, `message`, `retryable`, (optional) `details`. Empty on success |
| `benchmark` | Reserved for a published benchmark reference; always `null` for now (see [#11](https://github.com/ga4gh/gif-project-ai-agents/issues/11)). |
| `provenance` | `query_provenance` (what was asked), `response_provenance` (where/when the answer came from), and a response `timestamp`. |

The registry metadata is fetched from the same base URL as the requested endpoint; `get_registry_info` reuses its own payload. When that metadata is unavailable or has no usable spec version, `source.version` is `null`. This does not change the result or error of the primary request.

## Tools

All tools accept an optional `registry_url` (defaults to `https://registry.ga4gh.org/v1`).

| Tool | Registry endpoint | Description |
| --- | --- | --- |
| `list_services` | `GET /services` | List services, optionally filtered by `service_type` (matches `type.artifact`, e.g. `trs`, `wes`, `tes`, `drs`). |
| `get_service` | `GET /services/{serviceId}` | Get full details for one service by ID. |
| `list_service_types` | `GET /services/types` | List all distinct service types the registry exposes. |
| `get_registry_info` | `GET /service-info` | Get `service-info` metadata about the registry itself. |

## Sample request / response

The full payload pair lives under [`samples/`](samples/):

- [`list_services_request.json`](samples/list_services_request.json) — the MCP tool name and arguments.
- [`list_services_response.json`](samples/list_services_response.json) — the resulting envelope (`policy.decision: "allow"`).
- [`get_service_error_response.json`](samples/get_service_error_response.json) — a sample error response

Response shape, trimmed here to the structure (see the sample file for the full envelope):

```json
{
  "data": { "services": ["..."], "count": 1 },
  "source": { "endpoint": "https://registry.ga4gh.org/v1/services", "version": "1.0.0" },
  "trace": { "request_id": "req-...", "timing": { "start": "...", "end": "...", "duration_ms": 420 } },
  "policy": { "decision": "allow", "reason": { "code": "POLICY_OK", "message": "Request allowed." } },
  "errors": [],
  "benchmark": null,
  "provenance": {
    "query_provenance": { "...": "..." },
    "response_provenance": { "...": "..." },
    "timestamp": "..."
  }
}
```

## Running it

```bash
uv venv
source .venv/bin/activate
uv sync
```

```bash
# run directly
uv run python ga4gh_registry.py

# or inspect it interactively
# in the browser window, click Connect -> Tools -> List Tools, then pick a tool, fill in its arguments and click Run Tool
npx @modelcontextprotocol/inspector uv run python ga4gh_registry.py
```

Example `claude_desktop_config.json` entry:

```json
"ga4gh-service-registry": {
  "command": "uv",
  "args": ["--directory", "mcp/service-registry-mcp", "run", "python", "ga4gh_registry.py"]
}
```

## Testing

Unit tests mock `_fetch` directly — no network calls, no live registry dependency. Tests also verify endpoint-specific version discovery and unavailable metadata.

```bash
uv sync --extra test
uv run pytest
```

| File | Covers |
| --- | --- |
| `tests/test_list_services.py` | `list_services`: allow (unfiltered, filtered, no-match), deny, `registry_url` override, envelope shape |
| `tests/test_get_service.py` | `get_service`: allow, deny (404, connection error), envelope shape |
| `tests/test_list_service_types.py` | `list_service_types`: allow (populated, empty), deny, non-list payload handling, `registry_url` override, envelope shape |
| `tests/test_get_registry_info.py` | `get_registry_info`: allow, deny (404, 500), `benchmark` always `null`, `registry_url` override, envelope shape |
| `tests/test_samples.py` | Guards #4/#5/#6 directly against the committed `samples/` files, not just inline mocks |

## Claude Code CLI

You can use this MCP server directly within the Claude Code CLI. First, register the MCP server by running the following command **from the repo root**:

```bash
claude mcp add ga4gh-registry -- uv --directory "$(pwd)/mcp/service-registry-mcp" run python ga4gh_registry.py
```

Then start `claude` from the repo root. Confirm the MCP server was added with the command `/mcp`. The server `ga4gh-registry` should be listed under **Local MCPs**.

The following table displays example prompts and the resulting tools that Claude should invoke. By default, all prompts will make API calls to the default service registry (https://registry.ga4gh.org/v1). You can also specify a custom service registry endpoint directly in your prompt.

| Prompt | Tools called and expected output |
|--------|----------------------------------|
| "What types of services does the GA4GH registry list?" | `list_service_types` — returns all unique service types in the GA4GH registry |
| "Find WES services I could run a workflow on." | `list_services` — returns all services with a service type of `wes` |
| "Which TRS services are registered?" | `list_services` — returns all services with a service type of `trs` |
| "Give me details for org.dockstore.dockstoreapi." | `get_service` — returns service info for the specified service |
| "Who runs this registry?" | `get_registry_info` — returns service info for the service registry itself |
| "Look up service does-not-exist." | `get_service` — returns `404` because no service by that id exists |
| "List services from the registry at https://example.invalid/v1." | `list_services` — request fails because there is no service registry at the specified URL |

## Credits

Adapted from the `ga4gh-registry` server in [vsmalladi/ga4gh-mcp](https://github.com/vsmalladi/ga4gh-mcp/blob/main/servers/ga4gh_registry.py), updated to call the endpoints actually defined in [`service-registry.yaml`](https://github.com/ga4gh/ga4gh-service-registry/blob/develop/service-registry.yaml) (including the dedicated `/services/types` endpoint and the `service-info` schema's real field names) and to return the standardized envelope described above instead of a formatted text summary.
