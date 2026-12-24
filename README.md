# Task Manager API

A REST API for managing personal to-do lists, built with **FastAPI** and **SQLModel**. Users register and log in, and each user can create, read, update and delete only their own tasks.

**Live demo:** `https://task-api-3wnp.onrender.com/docs`
*(Hosted on a free plan, so the first request after a period of inactivity may take around 30 seconds.)*

## Features

- User registration and login
- Passwords stored as Argon2 hashes, never in plain text
- Token-based authentication (JWT) with 30-minute expiry
- Full CRUD for tasks, scoped to the logged-in user
- Input validation with clear error responses
- Interactive API documentation at `/docs`
- Automated tests with pytest
- SQLite for local development, PostgreSQL in production

## Tech stack

| Area | Tools |
|---|---|
| Framework | FastAPI |
| Database layer | SQLModel (SQLAlchemy + Pydantic) |
| Database | SQLite (local), PostgreSQL (production) |
| Authentication | PyJWT, pwdlib (Argon2) |
| Testing | pytest, FastAPI TestClient |
| Hosting | Render |

## Project structure

```
task-api/
├── main.py            # application code: models, auth, routes
├── test_main.py       # automated tests
├── requirements.txt   # Python dependencies
├── .gitignore
└── README.md
```

## API endpoints

| Method | Route | Auth | Description |
|---|---|---|---|
| POST | `/register` | No | Create a user account |
| POST | `/login` | No | Log in and receive an access token |
| GET | `/tasks` | Yes | List your tasks |
| GET | `/tasks/{task_id}` | Yes | Get one of your tasks |
| POST | `/tasks` | Yes | Create a task |
| PATCH | `/tasks/{task_id}` | Yes | Update a task (partial update) |
| DELETE | `/tasks/{task_id}` | Yes | Delete a task |

A task looks like this:

```json
{
  "id": 1,
  "title": "Buy milk",
  "done": false,
  "owner_id": 1
}
```

Requesting another user's task returns `404 Not Found`, so the existence of other users' tasks is never revealed.

## Getting started

### Prerequisites

- Python 3.10 or newer
- Git

### Installation

```powershell
git clone https://github.com/BhupendraBhaskar/task-api.git
cd task-api
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate the environment with `source venv/bin/activate` instead.

### Configuration

The app reads two environment variables.

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | Yes | Secret used to sign login tokens. Keep it private. |
| `DATABASE_URL` | No | Database address. Defaults to a local SQLite file (`tasks.db`). |

Generate a secret key:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Set it for the current terminal session (PowerShell):

```powershell
$env:SECRET_KEY = "paste-your-generated-key-here"
```

On macOS or Linux: `export SECRET_KEY="paste-your-generated-key-here"`.

To use PostgreSQL instead of SQLite, also set `DATABASE_URL`, for example:

```
postgresql://USER:PASSWORD@HOST:5432/DATABASE_NAME
```

The code converts the URL to use the `psycopg` driver automatically.

### Run the server

```powershell
python -m uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive documentation.

### Try it in the browser

1. Open `/docs` and run **POST /register** with `{"username": "alice", "password": "password123"}`.
2. Click **Authorize**, enter the same username and password, and close the dialog.
3. Run **POST /tasks** with `{"title": "My first task"}`.
4. Run **GET /tasks** to see it listed.

### Try it with curl

```bash
# register
curl -X POST http://127.0.0.1:8000/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "password123"}'

# log in (form data, not JSON) and copy the access_token from the response
curl -X POST http://127.0.0.1:8000/login \
  -d "username=alice&password=password123"

# create a task
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Buy milk"}'

# list your tasks
curl http://127.0.0.1:8000/tasks -H "Authorization: Bearer YOUR_TOKEN"
```

On Windows PowerShell, quoting JSON in `curl` is awkward, so the `/docs` page is easier.

## Running the tests

The tests use a temporary in-memory database, so your real data is never touched. `SECRET_KEY` must still be set, because the app reads it when imported.

```powershell
$env:SECRET_KEY = "any-value-for-testing"
python -m pytest -v
```

## Deployment (Render)

1. Push the repository to GitHub.
2. On Render, create a **PostgreSQL** database in the same region as your web service.
3. Create a **Web Service** from the repository:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. In the web service's **Environment Variables**, add:
   - `SECRET_KEY`: a new random key, different from your local one
   - `DATABASE_URL`: the database's **Internal Database URL**
5. Deploy, then open `/docs` on the service URL.

**Notes:**

- Free Render PostgreSQL databases expire after a limited period, so upgrade or migrate before then.
- If the build uses a Python version that is too old or too new, set a `PYTHON_VERSION` environment variable such as `3.12.3`.

## Security notes

- Never commit `SECRET_KEY`, `DATABASE_URL` or any `.env` file. They are listed in `.gitignore` where applicable.
- Rotating `SECRET_KEY` invalidates all existing tokens, so users must log in again.
- Tokens expire after 30 minutes.

## Possible improvements

- Filtering and pagination (`?done=false&limit=10&offset=0`)
- Database migrations with Alembic
- Refresh tokens for longer sessions
- A frontend that uses the API
- Rate limiting on the login route

## License

Add a license of your choice (for example MIT) before sharing the project publicly.
