# FastAPI + MongoDB REST API Starter

Production-ready REST API built with **Python 3.11+**, **FastAPI**, **Motor (async MongoDB)**, **PyMongo**, **Pydantic v2**, and **pydantic-settings**.

## Project Structure

```text
app/
├── main.py                  # FastAPI app, async lifespan, CORS, /health, router v1
├── core/
│   ├── config.py            # BaseSettings reading .env, mongodb_url property
│   └── database.py          # AsyncIOMotorClient, get_db(), index & close helpers
├── models/                  # MongoDB document mappers (user, question, game)
├── schemas/                 # Pydantic v2 request/response models (auth, question, game)
├── repositories/            # Async Motor queries (user, question, game)
├── services/                # Business logic (auth, question, game)
├── api/
│   └── v1/
│       ├── router.py        # Aggregates v1 endpoints; protects all but signup/login
│       └── endpoints/
│           ├── auth.py      # /auth/signup, /auth/login, /auth/me
│           ├── questions.py # /questions CRUD
│           └── game.py      # /game start, answer, finish, history, stats, leaderboard
└── tests/                   # Async API tests
```

## Setup

1. **Create and activate a virtual environment (Python 3.11+ recommended):**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**

   ```bash
   cp .env.example .env
   ```

   Update `.env` with your MongoDB connection settings (`MONGODB_HOST`, `MONGODB_PORT`, `MONGODB_DATABASE`, or `MONGODB_URL` for Atlas/custom URIs).

4. **Start MongoDB (if running locally via Homebrew):**

   ```bash
   brew services start mongodb-community
   ```

## Running the Server

Start the development server with auto-reload:

```bash
uvicorn app.main:app --reload
```

Interactive API docs will be available at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Health check: `http://127.0.0.1:8000/health`

## Running Tests

```bash
pytest
```
