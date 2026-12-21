# Running PandaBuddy Community

The smallest deployment is one Python process, one reviewed local snapshot and a modern browser. Run the [empty-to-guide walkthrough](README.md#build-a-real-guide-first) on the host first. The UI is served from the same origin as the FastAPI backend. No JavaScript bundler, database, hosted model, tile account or background worker is required for local planning.

## Local server

Use a dedicated Python 3.11 or 3.12 environment on macOS, Linux or WSL2. The **collector** uses POSIX file locking. A first install requires access to the Python package index or a local package mirror. Discovery needs Wikidata and English Wikipedia. The optional heritage import needs UNESCO. Once you have a snapshot, local planning can work without outbound traffic.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
# Optional server-side renderers
python -m pip install -r requirements-export.txt
python -B collect.py status
python -B server.py --port 8765
```

Visit [the application](http://127.0.0.1:8765/), [health](http://127.0.0.1:8765/healthz) or [OpenAPI](http://127.0.0.1:8765/openapi.json). Health reports the number of places and the short version. A healthy empty library cannot plan a real route. Check the count and test a few names before sharing it. Use a different port for a different workspace. Browser storage is scoped to the origin, including the port.

## Docker

The runtime image contains the server, web client, license and PDF/Word renderer. It does not collect data or serve the documentation. Keep the editor, inputs, traces and provider secrets outside the image. The local user needs permission to read the mounted file.

```sh
test -s "$PWD/.runtime/library.json"
docker build -t pandabuddy-community:local .
docker run --rm --name panda-community \
  -u "$(id -u):$(id -g)" -p 127.0.0.1:8765:8765 \
  --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  --mount type=bind,src="$PWD/.runtime/library.json",dst=/guide/library.json,readonly \
  pandabuddy-community:local
```

In another terminal, check `curl -fsS http://127.0.0.1:8765/healthz`. Replace the file path if you set `PANDA_HOME` on the host. Publication uses atomic replacement. Stop and recreate a **single-file bind mount** after each publication or rollback, then verify the version again. The example has a read-only root, so file tracing is disabled. To persist traces, supply a dedicated writable work directory with only the published snapshot. Never mount the original collection workspace into a public server.

## Settings

The process reads environment variables on startup. It does not automatically load a dotenv file.

| Variable | Meaning |
| --- | --- |
| `PANDA_HOME` | Absolute working directory preferred. Default `.runtime` beside the source, `/guide` in Docker. |
| `PANDA_MODEL_BASE` and `PANDA_MODEL` | Optional OpenAI-compatible base URL and model identifier. Set both together. The client appends `/chat/completions`. Use HTTPS or a loopback HTTP provider. |
| `PANDA_MODEL_KEY_FILE` | Recommended path to a read-only secret file supplied by your runtime. `PANDA_MODEL_KEY` is an alternative in the process environment. No token is needed for a local provider that requires none. |
| `PANDA_MODEL_TOOLS=1` | Allow a capable provider to request up to four read-only calls over two tool rounds, at most three model requests per question. Disabled by default. |
| `PANDA_OSM_TILES=1` | Offer a user-initiated street layer. Pins work with this off. See [map conditions](NOTICE.md). |
| `PANDA_TRACE=1` | Write opt-in JSON lines to `PANDA_HOME/traces.jsonl` if writable. File errors are nonfatal. Configure retention separately. |
| `PANDA_ORIGIN` | Exact public HTTPS origin including any nonstandard port, without a path. Default accepts HTTP on localhost or 127.0.0.1. |
| `PANDA_SOURCE_URL` | Public HTTPS link to the corresponding source for this deployment. The footer uses the upstream repository by default. |

### Optional language model

For a compatible model server **already running** on the same machine, substitute the model identifier it exposes.

```sh
PANDA_MODEL_BASE=http://127.0.0.1:8080/v1 PANDA_MODEL=YOUR_MODEL_ID python -B server.py
```

The request uses non-streaming chat completions. It contains the current question, up to six recent text entries, selection, preferences, dates, retrieved candidates and evidence. Enable a provider only if it is permitted to receive those fields. Tool results can also include source URLs. Credentials belong on the server. Avoid tokens in URLs, shell history, notebooks and client code. A provider needs to follow the [response shape](guide/assistant.py). Unusable responses fall back to local results with an explicit status. A valid JSON object does not establish factual accuracy.

### Local MCP client

```sh
python -m pip install -r requirements-mcp.txt
python -B -m unittest tests.test_service.Protocol
```

Start `mcp_server.py` as a child process using your MCP client's stdio settings. Replace both absolute paths below. The client starts the server and handles protocol messages. Do not type chat questions into its terminal.

```json
{
  "mcpServers": {
    "pandabuddy": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-B", "/absolute/path/to/mcp_server.py"],
      "env": {"PANDA_HOME": "/absolute/path/to/published-guide"}
    }
  }
}
```

Use `search_places(query)` for candidate identifiers, `check_evidence(place_id, topic, visit_date)` to examine one claim, and `route_preview(ids, count, start, reorder)` to arrange selected places. Compare returned `snapshot` values between calls if the library may change. The protocol adapter returns data only. It cannot import, publish or book. It shares lookup functions with the web app. The web model's function calls execute in process without a second MCP server. Only use trusted clients that can receive your whole published dataset.

## HTTP example

```sh
base=http://127.0.0.1:8765
curl -fsS "$base/api/search" -H "Origin: $base" -H "Content-Type: application/json" \
  --data '{"query":"Suzhou","limit":3}'
```

Use the full `version` from `GET /api/catalog` for `POST /api/ask`, `/api/plan` and `/api/document`. Supply `place_id`, `topic` and optional ISO `visit_date` to `POST /api/evidence`. The OpenAPI schema defines all required fields. POST requests need JSON, the correct Origin and a Content-Length of 1–65,536 bytes. A 409 means the snapshot changed. Reload before editing. A 422 indicates a schema or value error. A 503 may reflect the concurrency guard or a renderer failure. Inspect the result before retrying a model request.

## Before allowing external users

- Place the service behind authentication, HTTPS and a reverse proxy that preserves the original Host, Origin and body length. Keep the application listener on loopback. Set `PANDA_ORIGIN` and test that a different origin is rejected. Set proxy size, concurrency, rate and timeout limits. Apply independent provider quotas. The in-process concurrency guard covers three simultaneous model or document jobs per process.
- The app has **no account or tenant isolation**. Every connected client may retrieve the entire published guide. Limit each deployment to a single trusted audience. Use separate workspaces and hosts for separate audiences. Do not use this design for restricted customer records.
- Browser local storage holds questions, responses, notes, saved drafts and preferences. Deleting a conversation removes its local entry. Downloads, service-provider records and external logs are separate. Keep sensitive content off shared devices. Configure logs to omit request bodies. Trace events contain stage names, status, latency, request ID, outcome and a snapshot prefix. They intentionally omit message content. Test retention and removal yourself.
- Third-party model requests, map tile loads and outbound links have different destinations. Disable the first two for local-only use and avoid opening external links. A private deployment still requires its own review of communications, dependencies, access controls and residency.
- Review [the license](LICENSE#L540), update the source link when modifying the service, and verify rights for each source and exported field. Test a fresh snapshot, a missing claim, an expired claim and a failed model request before rollout. Record the last working version so you can restore it.
