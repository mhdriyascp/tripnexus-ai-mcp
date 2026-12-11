# Tripnexus AI

Tripnexus AI is a natural-language travel planner. Describe a trip in the web app to get flight guidance, hotel suggestions, and an itinerary informed by the destination's weather.

## What it does

- Accepts free-form travel requests and suggested destination prompts.
- Uses airport and airline information from AviationStack to suggest routes and estimate fares.
- Searches for hotel information with Tavily.
- Uses the chat model selected in `backend.py` to write the itinerary and final travel response.
- Saves conversation state through a LangGraph PostgreSQL checkpointer.
- Provides a responsive FastAPI web interface with copy and PDF-download actions.

Flight prices are estimates. Hotel suggestions come from web search.

## Project workflow

The web app sends the trip request and an optional thread ID to FastAPI. The planner reuses that ID or creates one, then runs the five agents in sequence. LangGraph saves checkpoints in PostgreSQL under that thread ID.

```mermaid
flowchart TD
    request["Trip request"] --> api["FastAPI · POST /api/travel"]
    api --> run["run_travel_agent"]
    run -.-> db[("PostgreSQL checkpoints")]
    run --> flight_agent["Flight agent"]
    flight_agent --> hotel_agent["Hotel agent"]
    hotel_agent --> weather_agent["Weather agent"]
    weather_agent --> itinerary_agent["Itinerary agent combines flight, hotel and weather results"]
    itinerary_agent --> final_agent["Final agent writes the travel response"]
    final_agent --> response["API returns the answer, itinerary, research and thread ID"]

    flight_agent -.-> aviation["AviationStack MCP · airports and airlines"]
    hotel_agent -.-> search["Tavily MCP · hotel search"]
    weather_agent -.-> weather["OpenWeather MCP · current conditions and forecast"]
```

## Stack

- Python 3.12+
- FastAPI, Uvicorn, Jinja2
- LangChain and LangGraph
- Groq, Tavily, AviationStack
- PostgreSQL with the LangGraph PostgreSQL checkpointer
- Plain HTML, CSS, and JavaScript

## Project layout

```text
app.py                      FastAPI application and local Uvicorn entry point
backend.py                  LangGraph agents, PostgreSQL checkpointer, planner function
Dockerfile                  Python 3.12 application image
.dockerignore               Excludes local environments, secrets, and build artifacts
docs/DEVELOPMENT.md         Architecture, request flow, and implementation guide
tools/flight_tool.py        Flight search and location-to-airport resolution
tools/tavily_search_tool.py Hotel web search
templates/index.html        Web page
static/styles.css           Responsive page styling
static/scripts.js           Prompt, API, copy, and PDF interactions
tests/test_main.py          Interactive end-to-end smoke script
docker-compose.yml          App and local development services
sample.env                  Basic environment template
```

For the detailed request lifecycle, module responsibilities, and API contract, see the [Developer Guide](docs/DEVELOPMENT.md).

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL, either local or hosted
- API keys for Groq and Tavily
- An AviationStack API key for flight search
- Docker Desktop only if using the services in `docker-compose.yml`

## Setup

Install the project dependencies and create your local environment file:

```bash
uv sync
cp sample.env .env
```

Add the application settings below to `.env`. Keep real keys and passwords private; `.env` is ignored by Git.

```dotenv
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
AVIATIONSTACK_API_KEY=your_aviationstack_api_key
DEFAULT_ORIGIN_IATA=DAC

DATABASE_URL=postgresql://<db-user>@localhost:5432/tripnexus_db?sslmode=disable
DOCKER_DATABASE_URL=postgresql://<db-user>@postgres:5432/tripnexus_db?sslmode=disable
```

`GROQ_API_KEY`, `TAVILY_API_KEY`, and `DATABASE_URL` are needed to run the planner. `AVIATIONSTACK_API_KEY` enables live flight search; without it, the app returns a flight-API configuration message. `DEFAULT_ORIGIN_IATA` is optional and defaults to `DAC` (Dhaka).

Use the standard `postgresql://` URL scheme with psycopg. If the password contains URL-reserved characters such as `@`, encode them in the URL (for example, `@` as `%40`). The backend defaults to `sslmode=disable` when no `sslmode` is supplied; for a hosted database that requires TLS, add `?sslmode=require`.

Use `DATABASE_URL` when running the app directly on your computer. Use `DOCKER_DATABASE_URL` for the Compose app service: containers connect to the database using the Compose service name `postgres`, not `localhost`.

## PostgreSQL with Docker Compose

The Compose file defines PostgreSQL, pgAdmin, pgweb, Redis, and Mailpit. Before starting Compose, configure at least:

```dotenv
POSTGRES_DB=tripnexus_db
POSTGRES_USER=dev_user
POSTGRES_PASSWORD=your_postgres_password
PGADMIN_PASSWORD=your_pgadmin_password
```

Set both database URLs to use the same PostgreSQL username, password, and database. `DATABASE_URL` uses `localhost`; `DOCKER_DATABASE_URL` uses the Compose hostname `postgres`. The Compose file uses an external PostgreSQL volume named `crm_postgres_data`; if it does not already exist, create it before starting PostgreSQL:

```bash
docker volume create crm_postgres_data
docker compose up -d postgres
```

Build and run the web app with its PostgreSQL dependency:

```bash
docker compose up --build -d app
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The host port defaults to `8000`; override it with `APP_PORT` if that port is already in use. Check the app logs with `docker compose logs -f app`; stop the Compose services with `docker compose down`.

The external Redis volume is named `crm_redis_data`. Create it as well if starting the Redis service and it does not already exist:

```bash
docker volume create crm_redis_data
```

To start the app and all development services:

```bash
docker compose up --build -d
```

The default local ports are PostgreSQL `5432`, pgAdmin `5050`, pgweb `8081`, Redis `6379`, and Mailpit web/SMTP `8025`/`1025`. Set `PGWEB_DATABASE_URL` if you want pgweb to connect to the database.

PostgreSQL initialization variables do not change the credentials inside an already-initialized data volume. For an existing volume, make sure `DATABASE_URL` uses the database's current credentials.

## Run the web app

From the project directory:

```bash
uv run app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The app starts Uvicorn with reload enabled. Alternatively:

```bash
uv run uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

The application imports `backend.py` at startup, which connects to PostgreSQL and initializes the LangGraph checkpointer. Ensure PostgreSQL is available and `DATABASE_URL` is correct before starting the web app.

## API

### `GET /health`

Returns a simple health response:

```json
{
  "status": "ok",
  "message": "AI Travel Planner API is running"
}
```

### `POST /api/travel`

Request:

```json
{
  "message": "Plan a 7-day trip from Kerala to Dubai",
  "thread_id": null
}
```

`thread_id` is optional. Reuse a returned thread ID to continue a saved conversation.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/travel \
  -H "Content-Type: application/json" \
  -d '{"message":"Plan a 7-day trip from Kerala to Dubai"}'
```

A successful response includes `thread_id`, `answer`, `flight_results`, `hotel_results`, `itinerary`, and `llm_calls`. An empty message returns HTTP 400; planner errors return HTTP 500 with an error message.

## Tests and development

`tests/test_main.py` is currently an interactive smoke script rather than an automated pytest suite. After configuring the database and API keys, run it with:

```bash
uv run python tests/test_main.py
```

It prompts for a travel request and invokes the full planner, including external APIs. Automated pytest tests have not yet been added.

Add dependencies with:

```bash
uv add package-name
```

Regenerate the non-development `requirements.txt` after dependency changes:

```bash
uv export --format requirements.txt --no-dev --no-hashes -o requirements.txt
```

## Troubleshooting

- **Missing `GROQ_API_KEY`:** add a valid key to `.env`.
- **PostgreSQL password authentication failed:** ensure the URL password matches the credentials of the initialized database volume; URL-encode reserved characters.
- **Connection refused on port 5432:** start PostgreSQL and confirm that the configured port is available.
- **No flight data:** verify `AVIATIONSTACK_API_KEY`; AviationStack may return no live data for a requested route or time.
- **LangSmith tracing errors:** when tracing is enabled, configure a project or an agent address, not both at the same environment-precedence level. Set `LANGSMITH_TRACING=false` to disable tracing.
- **Markdown or PDF features unavailable:** the page loads Marked and html2pdf from CDNs, so those features require access to the CDN URLs.
