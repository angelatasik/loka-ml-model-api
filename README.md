# Loka ML Model API

A REST API that puts the ML team's Gen-AI chat model behind authenticated endpoints,
so it can be offered as a commercial service. Built with Python and FastAPI.

## Tech Stack

- Python 3.12+
- FastAPI
- pytest and HTTPX for testing
- Ruff for linting and formatting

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

## Quality Checks

```bash
ruff check .
ruff format --check .
pytest
```

## Development

The API implementation is in progress. Endpoint documentation will be added as features are implemented.