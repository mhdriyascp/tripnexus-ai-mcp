# Developer Guide

This guide explains how the application is assembled, how a travel request moves through it, and where to make changes.
For installation, environment setup, and run commands, start with the repository [README](../README.md).

## Application overview

Tripnexus is a server-rendered FastAPI application with a small JavaScript frontend. The backend builds a sequential LangGraph that gathers flight and hotel research, generates an itinerary, and formats the final response. PostgreSQL stores graph checkpoints so a conversation can continue when the browser submits its `thread_id` again.

```text
Browser
  ├─ GET /                  → app.py renders templates/index.html
  ├─ POST /api/travel       → app.py validates and calls run_travel_agent()
  │                            └─ backend.py invokes the compiled graph
  │                                ├─ flight_agent → tools/flight_tool.py → AviationStack
  │                                ├─ hotel_agent  → tools/tavily_search_tool.py → Tavily
  │                                ├─ itinerary_agent → Groq
  │                                └─ final_agent → Groq
  └─ /static/*              → static/styles.css and static/scripts.js

Graph checkpoints → PostgreSQL
```

## Request lifecycle

### Startup

1. Uvicorn imports `app.py`. The module mounts the static directory and configures Jinja templates.
2. `app.py` imports `run_travel_agent` from `backend.py`. Importing the backend is intentionally not side-effect free: it loads environment settings, validates `GROQ_API_KEY`, opens a PostgreSQL connection, initializes `PostgresSaver`, and compiles the graph.
3. `tools.tavily_search_tool` creates its Tavily client from `TAVILY_API_KEY`; `tools.flight_tool` loads the IATA airport database and reads flight-search configuration.
4. The app can serve requests after the database and required service configuration are available.

The Docker Compose app receives credentials as environment variables and uses `DOCKER_DATABASE_URL`, whose hostname must be the Compose database service name `postgres`. Running directly on the host uses `DATABASE_URL`, normally with `localhost`.

### Planning a trip

1. The browser sends `message` and an optional `thread_id` to `POST /api/travel`.
2. `TravelRequest` validates the request shape. The route trims the message and returns HTTP 400 if it is empty.
3. `run_travel_agent()` generates a `user_<uuid>` thread ID if none was provided, initializes the graph state, and invokes the compiled graph with that ID in the LangGraph configurable state.
4. The graph runs its nodes in order:
   - **Flight agent:** parses locations and route hints, resolves airport codes, and asks AviationStack for live flight-status information.
   - **Hotel agent:** asks Tavily for up to five web results related to hotels for the request.
   - **Itinerary agent:** asks the configured Groq model to draft a practical itinerary using the request and collected research.
   - **Final agent:** asks Groq to produce the user-facing response, including summary, flight information, hotel suggestions, day-by-day itinerary, budget, and recommendations.
5. LangGraph checkpoints the conversation to PostgreSQL. The backend returns the final answer and intermediate result fields; the API serializes them as JSON.
6. The browser renders the answer as Markdown when the `marked` CDN script is available, stores the returned thread ID in `localStorage`, and exposes copy and PDF actions.

`TravelState.messages` uses an append reducer (`operator.add`), so each node's messages are accumulated rather than replacing earlier messages. The nodes also return partial state updates such as `flight_results`, `hotel_results`, `itinerary`, and `llm_calls`.

## Backend modules

### `app.py`

The FastAPI layer owns HTTP concerns:

- `GET /` renders `templates/index.html`.
- `POST /api/travel` validates input, invokes the planner, and returns JSON.
- `GET /health` is a liveness endpoint used by Docker's health check.
- `/static` serves the frontend assets.

Keep orchestration and third-party API calls in the backend or tool modules rather than in route handlers.

### `backend.py`

This module configures the Groq model and LangGraph workflow. The four graph nodes are deliberately sequential because later nodes consume earlier nodes' state. `run_travel_agent(user_input, thread_id)` is the backend entry point used by both FastAPI and the interactive smoke script.

The PostgreSQL connection and `checkpointer.setup()` currently happen at module import time. Consequently, a database outage or invalid database URL prevents the web application from starting, rather than only failing individual planning requests.

### `tools/flight_tool.py`

The flight integration is split into route parsing and provider access:

- `clean_text()` removes common travel words and punctuation to help match locations.
- `resolve_location_to_iata()` checks direct IATA codes, preferred city airports, country matches, and then airport-database matches.
- `parse_route()` recognizes global-flight requests, explicit airport codes, “from X to Y”, “to Y from X”, one-sided routes, and location mentions.
- `search_flights()` sends the resolved route to AviationStack and formats results for the LLM.

`DEFAULT_ORIGIN_IATA` is used when a request identifies only one destination. The built-in airport maps are convenience preferences; the airport database provides fallback matches. AviationStack returns flight/status data, not ticket prices.

### `tools/tavily_search_tool.py`

Creates a Tavily client and formats up to five result titles, URLs, and shortened snippets into Markdown-friendly text for the agents.

### `template.py`

This is a standalone project-scaffolding utility, not part of the Tripnexus web startup path. It creates a minimal uv-managed Python project and refuses to overwrite a directory that already contains a project environment or `pyproject.toml`.

## Frontend

### `templates/index.html`

Contains the accessible page structure and the DOM IDs used by the JavaScript. Keep these integration IDs stable unless the corresponding selectors in `static/scripts.js` are updated:

- `userInput`, `sendBtn`, `btnText`, and `btnLoader` drive prompt submission and loading state.
- `resultSection`, `resultBox`, and `threadInfo` display the planner response.
- `errorBox` displays validation and request errors.
- `.copy-btn` and `.download-btn` are used by the copy and PDF actions.

### `static/scripts.js`

Owns browser-side behavior: suggested prompts, loading and error state, the `/api/travel` request, thread ID persistence, Markdown rendering, clipboard copy, PDF export, and the Ctrl+Enter shortcut. The backend remains the source of truth for planning and API keys.

Marked and html2pdf are loaded from CDNs in the template. If those scripts cannot load, the response falls back to plain text, while PDF export is unavailable.

### `static/styles.css`

Defines the visual theme, hero illustration, planner form, response formatting, responsive layouts, reduced-motion behavior, and print-specific rules. The mobile breakpoint changes the hero and planner to a single-column layout.

## Configuration and integrations

The local `.env` file is ignored by Git and must not be copied into the Docker image. For host execution, the backend reads:

- `GROQ_API_KEY` — required for itinerary and final-response generation.
- `TAVILY_API_KEY` — used for hotel research.
- `AVIATIONSTACK_API_KEY` — enables flight search; without it, the flight tool returns a configuration message.
- `DATABASE_URL` — PostgreSQL URL for a host-run app.
- `DEFAULT_ORIGIN_IATA` — optional fallback departure airport; defaults to `DAC`.

Compose passes the app only the settings it needs and uses `DOCKER_DATABASE_URL` so the app resolves PostgreSQL by service name. URL-encode reserved characters in PostgreSQL usernames/passwords. The backend defaults to `sslmode=disable` when the URL has no `sslmode`; a hosted database may require `sslmode=require`.

The Compose file also defines pgAdmin, pgweb, Redis, and Mailpit for local development. The planner currently uses PostgreSQL; the other services are infrastructure utilities and are not called by the graph.

## API contract

### `GET /health`

Returns a small JSON liveness response. It does not make an LLM or search-provider request.

### `POST /api/travel`

Accepts:

```json
{
  "message": "Plan a 7-day trip from Kerala to Dubai",
  "thread_id": null
}
```

`thread_id` may be omitted or set to `null` to create a new conversation. Reusing the returned ID resumes its checkpointed graph thread. A successful response contains:

- `success`
- `thread_id`
- `answer`
- `flight_results`
- `hotel_results`
- `itinerary`
- `llm_calls`

Empty messages return HTTP 400. Exceptions raised while planning are logged by the route and returned as HTTP 500 JSON.

## Docker workflow

`Dockerfile` installs locked, production-only dependencies with uv, copies only runtime application files, and runs Uvicorn as an unprivileged user. `.dockerignore` keeps Git metadata, virtual environments, caches, and `.env` files out of the build context.

The Compose `app` service waits for the `postgres` service health check, binds the web port to loopback by default, and has its own `/health` check. Set `APP_PORT` to change the host port. PostgreSQL uses a persistent external volume; changing `POSTGRES_PASSWORD` does not alter credentials already stored in that database volume.

## Testing and maintenance

`tests/test_main.py` is an interactive smoke script, not a pytest test case. It imports the backend, prompts for a request, and reaches PostgreSQL plus the configured providers. Run it only after local configuration is complete:

```bash
uv run python tests/test_main.py
```

Automated unit tests are not currently present. When adding tests, keep route and graph tests isolated from live APIs and PostgreSQL where practical.

Use `uv add package-name` to add dependencies, then regenerate the exported requirements file with:

```bash
uv export --format requirements.txt --no-dev --no-hashes -o requirements.txt
```

If LangSmith tracing is enabled, choose either a project destination or an agent address at the same environment-precedence level. Do not configure both `LANGSMITH_PROJECT` and `LANGSMITH_AGENT_ID`/`LANGSMITH_AGENT_ENVIRONMENT`; set `LANGSMITH_TRACING=false` to turn tracing off.
