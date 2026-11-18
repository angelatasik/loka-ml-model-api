
# Loka ML Model API

A REST API built with Python and FastAPI that exposes a Gen-AI chat model through authenticated synchronous and asynchronous endpoints.

The application supports PostgreSQL persistence, API-key authentication, background job processing, and a persistent per-user model-call limit.

## Tech Stack

- Python 3.12+
- FastAPI and Pydantic
- PostgreSQL 16 and SQLAlchemy 2
- Docker and Docker Compose
- FastAPI BackgroundTasks
- pytest and HTTPX
- Ruff
- GitHub Actions

## Features

- Synchronous ML model execution
- Asynchronous model execution with job status tracking
- API-key authentication and user-specific access control
- PostgreSQL persistence of model calls and asynchronous jobs
- Three model calls per user, shared across both execution endpoints
- Atomic quota enforcement to prevent concurrent requests from exceeding the limit
- Automated API, authentication, database, and concurrency tests

## Getting Started

### Prerequisites

- Docker with Docker Compose

### Run with Docker Compose

1. Clone the repository and navigate to the project directory.

2. Build and start the application:

   ```bash
   docker compose up -d --build
   ```

   Docker Compose automatically:
   - Starts PostgreSQL
   - Waits for the database to become healthy
   - Initializes the database tables
   - Starts the FastAPI application

3. Create a user and generate an API key:

   ```bash
   docker compose exec api python -m scripts.create_api_key
   ```

   Save the generated API key securely. It is displayed only once.

4. Open Swagger UI:

   http://127.0.0.1:8000/docs

   Click **Authorize** and enter your generated API key.

### Verify the Application

Check the running services:

```bash
docker compose ps -a
```

The `db` and `api` services should be running, while the `init` service should have exited successfully.

Check the health endpoint:

```bash
curl -i http://127.0.0.1:8000/health_check
```

Expected response: `204 No Content`.

The health endpoint is a lightweight liveness check and does not verify database connectivity.

## Local Development (Without the API Container)

For development outside Docker, Python 3.12+ is required.

1. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install the project and development dependencies:

   ```bash
   python -m pip install -e ".[dev]"
   ```

3. Create the environment file:

   ```bash
   cp .env.example .env
   ```

   The local database configuration should be:

   ```env
   DATABASE_URL=postgresql+psycopg://loka:loka@localhost:5432/loka_db
   ```

4. Start PostgreSQL and initialize the database:

   ```bash
   docker compose up -d db
   python -m scripts.init_db
   ```

5. Generate an API key:

   ```bash
   python -m scripts.create_api_key
   ```

6. Start the FastAPI development server:

   ```bash
   fastapi dev app/main.py
   ```

Swagger UI is available at http://127.0.0.1:8000/docs.

The provided database credentials are intended for local development only.

## Authentication

All model-related endpoints require an API key in the `X-API-Key` request header:

```http
X-API-Key: your-api-key
```

API keys are associated with users and stored as SHA-256 hashes rather than plaintext.

- Missing, invalid, or inactive API keys return `401 Unauthorized`.
- Users can retrieve only their own asynchronous jobs.
- The `/health_check` endpoint does not require authentication.

## API Endpoints

### GET /health_check

Checks whether the application is running.

**Response:** `204 No Content`

No authentication or request body is required.

### POST /call_model

Authenticates the user, executes the ML model synchronously, and saves the execution details to PostgreSQL.

**Request:**

```json
{
  "prompt": "Hello"
}
```

**Response:** `201 Created`

```json
{
  "response": "dummy response from prompt: Hello"
}
```

Each request that reaches the model creates a `ModelCall` record containing the user ID, UTC timestamp, prompt, response, execution duration in seconds, and status (`completed` or `failed`).

If the model raises an exception, the API returns `500 Internal Server Error`. The failed call is recorded with a `NULL` response and consumes one of the user's three calls.

### POST /async_call_model

Authenticates the user, creates a background job, and returns its ID so the client can check the result later.

**Request:**

```json
{
  "prompt": "Hello"
}
```

**Response:** `200 OK`

```json
{
  "job_id": "generated-job-uuid"
}
```

When the API accepts the request, it saves the job as `pending` and reserves one call from the user's shared three-call quota in the same transaction.

The worker marks the job as `running` and executes the model. It then saves the final job status (`completed` or `failed`) and the corresponding `ModelCall` record in a single transaction.

Use `GET /async_call_status?job_id=<job_id>` to retrieve the result. If the model fails, the status endpoint returns `200 OK` with `job_status` set to `failed` and `response` set to `null`. The job still counts as the one call reserved at submission.

### GET /async_call_status

Retrieves the execution status and result of an asynchronous job.

**Query parameter:**

- `job_id` — ID returned by `/async_call_model`

**Example:**

```http
GET /async_call_status?job_id=generated-job-uuid
```

**Response:** `200 OK`

```json
{
  "job_status": "completed",
  "response": "dummy response from prompt: Hello"
}
```

Possible job statuses:

- `pending` — Job created but not yet started
- `running` — Model execution in progress
- `completed` — Model execution completed successfully
- `failed` — Model execution encountered an error

For jobs that have not completed successfully, `response` is `null`.

Nonexistent jobs and jobs belonging to another user return `404 Not Found`.

## Request Validation and Error Handling

The API uses Pydantic for request validation.

- `prompt` is required and must be a string.
- Empty and whitespace-only prompts are rejected.
- Invalid request data returns `422 Unprocessable Entity`.
- Invalid or missing API keys return `401 Unauthorized`.
- Nonexistent or unauthorized jobs return `404 Not Found`.
- Requests exceeding the model-call limit return `429 Too Many Requests`.

## Model Call Limit

Each authenticated user is allowed a maximum of **three model calls**.

The limit is shared between:

- `POST /call_model`
- `POST /async_call_model`

Calls are counted when execution is accepted. Asynchronous jobs consume a call when they are created, including jobs that are pending or running. Failed model executions also consume a call.

After three calls, additional requests return:

**Response:** `429 Too Many Requests`

```json
{
  "detail": "Model call limit exceeded. Maximum 3 calls per user."
}
```

### Quota Implementation

- The `User` model stores the persistent `calls_used` counter.
- Quota reservations use an atomic database update.
- Concurrent requests cannot reserve more than three calls for the same user.
- The quota is associated with the user, not the API key.
- Retrieving asynchronous job status does not consume a call.
- The quota persists across application restarts.

## Testing

The project includes automated tests for:

- API responses and request validation
- API-key authentication
- Database persistence
- Synchronous and asynchronous model execution
- Background job processing and failure handling
- Job status retrieval and ownership validation
- Per-user call limits
- Transaction rollback behavior
- PostgreSQL concurrency safety

### Run SQLite-Based Tests

```bash
pytest -v -m "not postgres"
```

These tests use isolated in-memory SQLite databases and do not require PostgreSQL or a `.env` file.

### Run PostgreSQL Concurrency Test

The PostgreSQL integration test verifies that concurrent quota reservations cannot exceed the three-call limit.

Start PostgreSQL:

```bash
docker compose up -d db
```

Configure the database connection and initialize the tables:

```bash
export DATABASE_URL=postgresql+psycopg://loka:loka@localhost:5432/loka_db
python -m scripts.init_db
```

Run the integration test:

```bash
pytest -m postgres -v
```

The test creates a temporary user and performs ten concurrent quota reservation attempts.

Expected result:

- 3 successful reservations
- 7 rejected reservations

The test reads the database connection from the `DATABASE_URL` environment variable.

If `DATABASE_URL` is missing or does not specify PostgreSQL, the test is automatically skipped.

If PostgreSQL is configured but the database server is unavailable, the test will fail rather than skip.

### Run All Tests

With PostgreSQL running and `DATABASE_URL` configured as shown above:

```bash
pytest -v
```

This runs all tests, including the PostgreSQL concurrency test.

If `DATABASE_URL` is missing or does not specify PostgreSQL, the concurrency test is skipped and the SQLite-based tests run normally.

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

GitHub Actions is configured to run automated checks on pushes and pull requests targeting `main` and `develop`.

The CI workflow includes:

- Ruff linting
- Ruff formatting checks
- SQLite-based API tests
- PostgreSQL concurrency integration test

A PostgreSQL 16 service is started and initialized during CI before the integration test runs.

The workflow provides the PostgreSQL `DATABASE_URL` automatically, allowing the concurrency test to execute without additional configuration.

 ## Existing Database Migration

Docker Compose initializes fresh databases automatically using the current SQLAlchemy models. The migrations below apply to existing PostgreSQL databases.

Before applying a migration, stop the API and keep PostgreSQL running.

```bash
docker compose stop api
docker compose up -d --wait db
docker compose run --rm --build init
```

### 001 — Add the per-user model-call limit

Apply this migration once if the `users` table does not yet have a `calls_used` column. It adds the column and backfills each user's counter from existing model-call records and asynchronous jobs with a status of `pending`, `running`, or `failed`.

```bash
docker compose exec -T db psql -1 -v ON_ERROR_STOP=1 -U loka -d loka_db -f - < scripts/migrations/001_add_user_call_limit.sql
```

**Apply migration 001 only once.** Repeating the backfill can count an existing asynchronous job twice.

### 002 — Record successful and failed model calls

Apply this migration once if the `model_calls` table does not yet have a `status` column. It marks existing records as `completed` and allows failed executions to store a `NULL` response.

```bash
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U loka -d loka_db < scripts/migrations/002_add_model_call_status.sql
```

If both migrations apply, run `001` before `002`. Once the schema is ready, rebuild and start the application.

```bash
docker compose up -d --build
```

## Implementation Notes

- Synchronous model calls execute within the API request.
- Asynchronous model calls use FastAPI BackgroundTasks, with job statuses persisted in PostgreSQL.
- Background tasks execute within the API process and are not automatically recovered after an application restart.
- Users can access only their own asynchronous jobs.
- Synchronous quota reservations are persisted before model execution.
- Asynchronous job creation and quota reservation occur within the same database transaction.
- Model-call quotas are enforced atomically and persist across application restarts.
- Database migrations are managed manually for this assessment.

## Development Roadmap

- [x] Task 1 — Basic API endpoints and tests
- [x] Task 2 — Database persistence and API-key authentication
- [x] Task 3 — Docker Compose, asynchronous execution, job status tracking, and per-user call limits
