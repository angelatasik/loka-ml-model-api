# Loka ML Model API

A REST API that exposes the ML team's Gen-AI chat model through authenticated endpoints, allowing it to be offered as a commercial service. Built with Python and FastAPI.

## Tech Stack

- Python 3.12+
- FastAPI
- Pydantic for request and response validation
- PostgreSQL 16 and SQLAlchemy 2
- Docker and Docker Compose
- API-key authentication
- FastAPI BackgroundTasks for asynchronous model execution
- pytest and HTTPX for testing
- Ruff for linting and formatting
- GitHub Actions for CI

## Features

- Synchronous and asynchronous ML model execution

- Background job creation and status retrieval

- API-key authentication and user-specific access control

- PostgreSQL persistence of model execution details

- Persistent limit of three model calls per user

- Atomic quota enforcement to prevent concurrent requests from exceeding the limit

- Automated API, authentication, database, and concurrency tests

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
   docker compose up -d db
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

## Existing Database Migration

Before applying the migration, check the `schema_migrations` table (if it exists) to ensure that `001_add_user_call_limit` has not already been applied.

For databases created before the introduction of the model-call limit, apply the migration:

```bash
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U loka -d loka_db < scripts/migrations/001_add_user_call_limit.sql
```

The migration adds the `calls_used` column to the `users` table and initializes its value using existing model-call records and unfinished asynchronous jobs.

**Important:** This migration contains a historical data backfill and must only be applied once to an existing database. Do not rerun it, as doing so could incorrectly increase call counters.

### Migration Tracking

Migration tracking is managed manually using the `schema_migrations` table.

After successfully applying the migration, create the tracking table if it does not already exist:

```bash
docker compose exec db psql -U loka -d loka_db -c \
"CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(255) PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);"
```

Record the applied migration:

```bash
docker compose exec db psql -U loka -d loka_db -c \
"INSERT INTO schema_migrations (version)
 VALUES ('001_add_user_call_limit')
 ON CONFLICT (version) DO NOTHING;"
```

Verify the recorded migration:

```bash
docker compose exec db psql -U loka -d loka_db -c \
"SELECT version, applied_at FROM schema_migrations;"
```

The `schema_migrations` table records which migrations have been applied but does not automatically prevent SQL scripts from being executed again. Check the recorded versions before applying a migration to an existing database.

For a fresh database initialized using the current SQLAlchemy models, the `calls_used` column is created automatically, so this migration is not required.

## Running the API

### Local Development

Start the FastAPI development server:

```bash
fastapi dev app/main.py
```

### Docker Compose 

Alternatively, build and start the API and PostgreSQL services:

```bash
docker compose up -d --build
```

When using Docker, initialize the database if it has not already been initialized:

```bash
docker compose exec api python -m scripts.init_db
```

Interactive API documentation (Swagger UI) is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Authentication

All model-related endpoints require a valid API key supplied in the `X-API-Key` header.

```http
X-API-Key: your-api-key
```

API keys are associated with individual users and stored as SHA-256 hashes rather than plaintext.

In Swagger UI, click **Authorize** and enter the generated API key.

Missing, invalid, or inactive API keys return HTTP `401 Unauthorized`.

The `/health_check` endpoint does not require authentication.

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

### POST /async_call_model

Authenticates the user, creates an asynchronous model execution job, and schedules it for background processing.

**Request:**

```json
{
  "prompt": "Hello"
}
```

**Successful response:**

Status: `200 OK`

```json
{
  "job_id": "generated-job-uuid"
}
```

The job is initially stored with a `pending` status.

Background processing updates the job status and persists successful model execution details.

### GET /async_call_status

Retrieves the execution status and response of an asynchronous job.

**Query parameter:**

- `job_id` — ID returned by `/async_call_model`

**Example request:**

```http
GET /async_call_status?job_id=generated-job-uuid
```

**Successful response:**

Status: `200 OK`

```json
{
  "job_status": "completed",
  "response": "dummy response from prompt: Hello"
}
```

Possible job statuses:

- `pending` — Job has been created but execution has not started.
- `running` — Model execution is in progress.
- `completed` — Model execution finished successfully.
- `failed` — Model execution encountered an error.

For jobs that have not completed successfully, `response` is `null`.

Users can retrieve only their own jobs. Requests for nonexistent jobs or jobs belonging to another user return HTTP `404 Not Found`.

## Validation and Error Handling

- `prompt` is required and must be a string.
- Empty prompts are rejected.
- Invalid requests return HTTP `422 Unprocessable Entity`.
- Missing, invalid, or inactive API keys return HTTP `401 Unauthorized`.
- Nonexistent or unauthorized asynchronous jobs return HTTP `404 Not Found`.
- Requests exceeding the model-call limit return HTTP `429 Too Many Requests`.

## Model Call Limit

Each authenticated user is limited to a maximum of **three ML model calls**.

The limit is shared between `POST /call_model` and `POST /async_call_model`.

Calls are counted when execution is accepted. Asynchronous jobs consume a call when they are created, including jobs that are pending or running. Failed model executions also consume a call.

Once the limit is reached, additional model execution requests return HTTP `429 Too Many Requests`:

```json
{
  "detail": "Model call limit exceeded. Maximum 3 calls per user."
}
```

The quota is stored in PostgreSQL using the `calls_used` field on the `User` model.

Quota reservations use an atomic database update to prevent concurrent requests from exceeding the limit.

The quota is associated with the user rather than the API key, so multiple API keys belonging to the same user share the same limit.

Retrieving asynchronous job status does not consume a model call.

## Testing

The project includes automated tests covering:

- API endpoint responses and request validation
- API-key authentication
- Database persistence
- Synchronous and asynchronous model execution
- Background job success and failure handling
- Asynchronous job status retrieval and ownership validation
- Per-user model-call limits
- Shared quota enforcement across synchronous and asynchronous endpoints
- Transaction rollback behavior
- PostgreSQL concurrency safety

### Run Automated Tests:

```bash
pytest -v
```

Most tests use an isolated in-memory SQLite database.

### PostgreSQL Concurrency Test

The PostgreSQL integration test verifies that simultaneous quota reservations cannot exceed the three-call limit.

Start PostgreSQL:

```bash
docker compose up -d db
```

Run:

```bash
pytest tests/test_quota_postgres.py -v
```

The test creates a temporary user and executes ten concurrent reservation attempts. Exactly three reservations should succeed, while the remaining seven are rejected.

The test requires the local PostgreSQL database to be running and initialized.

To run the SQLite-based tests without the PostgreSQL integration test:

```bash
pytest -v -m "not postgres"
```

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

GitHub Actions runs the following checks on pushes and pull requests targeting `main` or `develop`:

- Ruff linting
- Ruff formatting
- Automated tests

The PostgreSQL concurrency integration test requires a running PostgreSQL instance and is intended to be run separately unless the CI environment is configured to provide one.

## Implementation Notes

- Synchronous model calls execute within the API request.
- Asynchronous model calls use FastAPI BackgroundTasks and persist their execution status in PostgreSQL.
- Job status retrieval is restricted to the authenticated job owner.
- Model-call quota reservations are persisted before synchronous model execution.
- Asynchronous job creation and quota reservation occur within the same database transaction.
- The model-call limit is enforced per user and persists across application restarts.
- Database migrations are managed manually for this assessment.

## Development Roadmap

- [x] Task 1 — Basic API endpoints and tests
- [x] Task 2 — Database persistence and API-key authentication
- [x] Task 3 — Model-call limits and remaining requirements
