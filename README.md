# Loka ML Model API

A REST API that puts the ML team's Gen-AI chat model behind authenticated endpoints,
so it can be offered as a commercial service. Built with Python and FastAPI.

## Tech Stack

- Python 3.12+
- FastAPI
- Pydantic for request and response validation
- PostgreSQL 16 and SQLAlchemy 2
- Docker Compose for local database setup
- API-key authentication
- pytest and HTTPX for testing
- Ruff for linting and formatting
- GitHub Actions for CI

## Local Setup

### Prerequisites

- Python 3.12 or newer
- Docker with Docker Compose

### Installation

1. Clone the repository and navigate to the project directory.
2. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the project and development dependencies:

   ```bash
   python -m pip install -e ".[dev]"
   ```

4. Create a `.env` file from the example:

   ```bash
   cp .env.example .env
   ```

   Configure `DATABASE_URL` in `.env` to match the PostgreSQL credentials in `compose.yaml`. With the provided local Docker configuration:

   ```env
   DATABASE_URL=postgresql+psycopg://loka:loka@localhost:5432/loka_db
   ```

5. Start PostgreSQL:

   ```bash
   docker compose up -d
   ```

6. Initialize the database tables:

   ```bash
   python -m scripts.init_db
   ```

7. Create a user and generate an API key:

   ```bash
   python -m scripts.create_api_key
   ```

   Save the generated API key securely. It is displayed only once.

## Running the API

```bash
fastapi dev app/main.py
```

Interactive API documentation (Swagger UI) is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## API Endpoints

### GET /health_check

Checks whether the application is running and responding to HTTP requests.

**Request:** No parameters or request body required.

**Response:**
- Status: `204 No Content`
- Body: Empty

This is a lightweight liveness check and does not verify external dependencies.

### POST /call_model

Authenticates the user, executes the ML model, and stores the invocation details in PostgreSQL.

**Authentication:**

Requires a valid API key in the `X-API-Key` header. In Swagger UI, click **Authorize** and enter the generated key.

**Request:**

```json
{
  "prompt": "Hello"
}
```

**Successful response:**

Status: `201 Created`

```json
{
  "response": "dummy response from prompt: Hello"
}
```

**Database persistence:**

Each successful model execution creates a `ModelCall` record containing:

- `user_id`
- `timestamp` (UTC)
- `prompt`
- `response`
- `duration` (seconds)

API keys are associated with users and stored as SHA-256 hashes rather than plaintext.

**Validation and errors:**

- `prompt` is required and must be a string.
- Empty prompts are rejected.
- Invalid requests return HTTP `422 Unprocessable Entity`.
- Missing, invalid, or inactive API keys return HTTP `401 Unauthorized`.

## Testing

Run all automated tests:

```bash
pytest -v
```

Tests cover API endpoints, request validation, API-key authentication, model execution, and database persistence. An isolated in-memory SQLite database is used for automated tests.

## Code Quality

Check linting:

```bash
ruff check .
```

Check formatting:

```bash
ruff format --check .
```

Apply formatting:

```bash
ruff format .
```

## Continuous Integration

GitHub Actions automatically runs the following checks on pushes and pull requests targeting `main` or `develop`:

- Ruff linting
- Ruff formatting
- Automated tests

## Development Roadmap

- [x] Task 1 — Basic API endpoints and tests
- [x] Task 2 — Database persistence and API-key authentication
- [ ] Task 3 — Model-call limits and remaining requirements
