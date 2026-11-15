# Loka ML Model API

A REST API that puts the ML team's Gen-AI chat model behind authenticated endpoints,
so it can be offered as a commercial service. Built with Python and FastAPI.

## Tech Stack

- Python 3.12+
- FastAPI
- Pydantic for request and response validation
- pytest and HTTPX for testing
- Ruff for linting and formatting
- GitHub Actions for CI

## Local Setup

### Prerequisites

- Python 3.12 or newer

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

## Running the API

```bash
fastapi dev app/main.py
```

Interactive API documentation (Swagger UI) is available at http://127.0.0.1:8000/docs.


## API Endpoints

### GET /health_check

Checks whether the application is running and responding to HTTP requests.

**Request:** No parameters or request body required.

**Response:**
- Status: `204 No Content`
- Body: Empty

This is a lightweight liveness check and does not verify external dependencies.

### POST /call_model

Runs synchronous inference using the provided ML model.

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

**Validation:**

- `prompt` is required and must be a string.
- Empty prompts are rejected.
- Invalid requests return HTTP `422 Unprocessable Entity`.

Authentication and database persistence will be introduced in Task 2.

## Testing

Run all automated tests:

```bash
pytest -v
```

The tests cover:

- Application initialization
- Health check status code and empty response body
- Successful model inference
- Empty prompt validation
- Missing prompt validation
- ML model integration using mocking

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
