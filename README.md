# 🤖 nexus-data-api

A small HTTP API built with FastAPI and Prisma Client Python that **creates, reads, updates and deletes projects** in a PostgreSQL database. The project endpoints require an API key.

[![Python CI](https://github.com/junesdream/nexus-data-api/actions/workflows/ci.yml/badge.svg)](https://github.com/junesdream/nexus-data-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![Prisma](https://img.shields.io/badge/ORM-Prisma-2D3748)
![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688)

---

## 🛠️ Tech Stack

- 🐍 Python 3.11 (same as the `Dockerfile` and CI)
- 🚀 FastAPI
- 🔷 Prisma Client Python with PostgreSQL
- 🦄 Uvicorn
- ✅ Pydantic

Package versions are not pinned in `requirements.txt`.

---

## 🚀 Getting Started

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Create the database
Start a local PostgreSQL in Docker. It has no password and only listens on your own machine:
```bash
docker run -d --name nexus-postgres -p 127.0.0.1:5433:5432 \
  -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=nexus postgres:17-alpine
docker exec nexus-postgres sh -c 'until pg_isready -h 127.0.0.1; do sleep 1; done'
```

The database is read from `DATABASE_URL`. Put it into a `.env` file in the project root:
```
DATABASE_URL="postgresql://postgres@127.0.0.1:5433/nexus"
```

Create the tables and generate the Prisma client:
```bash
prisma db push
```

### 3. Set the API key
The app reads the key from the environment variable `API_KEY` and does not start if it is unset or empty. Generate one and keep it out of the code and out of Git:
```bash
export API_KEY="$(openssl rand -hex 32)"
```

Alternatively add an `API_KEY="..."` line to `.env`, which Prisma loads on import. `.env` is listed in `.gitignore` and `.dockerignore`. The `curl` examples below expect `API_KEY` in your shell.

### 4. Start the application
```bash
uvicorn main:app --reload
```

The API then listens on `http://localhost:8000`.

## 📦 Docker

With the local database from above:
```bash
docker build -t nexus-data-api .
docker run -p 8000:8000 -e API_KEY \
  -e DATABASE_URL="postgresql://postgres@host.docker.internal:5433/nexus" nexus-data-api
```

`-e API_KEY` passes the variable from your shell into the container. On Linux, add `--add-host=host.docker.internal:host-gateway`.

The app listens on `PORT` (default `8000`). On start the container creates or updates the tables. If a schema change would drop data, it exits with an error instead.

---

## ☁️ Deploy for free: Render and Neon

1. In [Neon](https://neon.com), create a project on the Free plan in the Frankfurt region. Copy the **direct** connection string (connection pooling off). The app adds `connect_timeout=15` and `max_idle_connection_lifetime=240` to it, unless you set them yourself.
2. Push this repository to GitHub.
3. In [Render](https://render.com), choose **New > Blueprint** and select the repository. `render.yaml` defines a free Docker web service in Frankfurt with `/health` as health check.
4. Enter `DATABASE_URL` (from Neon) and `API_KEY` (for example from `openssl rand -hex 32`) when Render asks. They are marked `sync: false`, so they are never stored in the repository.

Limits of the free plans (check the current terms):

- Render stops the service after 15 minutes without requests; the next request takes about a minute. Free instance hours are limited to 750 per month and workspace.
- Neon suspends the database after 5 minutes without queries and wakes it on the next one. The app discards connections that were idle for 4 minutes, so the suspension does not break the next request. A database restart while connections are in use can still cause a single `500`. Storage and compute hours are limited.

Data from an older SQLite database (`prisma/dev.db`) is not transferred.

---

## 📡 Endpoints

### Authentication

Every `/projects` endpoint requires the header `X-API-Key`. A missing or wrong key returns `401` with `{"detail":"Invalid or missing API key"}`. In `/docs`, enter the key with the **Authorize** button.

The key travels in clear text over plain HTTP, so use HTTPS for anything beyond your own machine.

### `GET /health`: check that the app runs

No key needed. Returns `200` with `{"status":"ok"}`. It does not check the database.

```bash
curl http://localhost:8000/health
```

A project has these fields:

| Field | Type | Set by |
|---|---|---|
| `id` | integer | database (auto-increment) |
| `name` | string | client, required, at least 1 character, unique |
| `description` | string or `null` | client, optional |
| `status` | string | `"active"` on creation; any non-empty string via `PATCH` |
| `createdAt` | timestamp (UTC) | database |

### `GET /projects`: list all projects

```bash
curl -H "X-API-Key: $API_KEY" http://localhost:8000/projects
```

`200 OK`, an empty database returns `[]`:
```json
[{"id":1,"name":"Nexus","description":"Data API","status":"active","createdAt":"2027-01-01T01:36:46.640000Z"}]
```

- Always returns every project. There is no pagination, filtering or sorting; query parameters such as `?limit=1` are ignored.
- Projects are sorted by `id`.

### `POST /projects`: create a project

```bash
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "Nexus", "description": "Data API"}'
```

`201 Created`:
```json
{"id":1,"name":"Nexus","description":"Data API","status":"active","createdAt":"2027-01-01T01:36:46.640000Z"}
```

Without a description:
```bash
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "Nexus"}'
```

Invalid input, for example an empty name:
```bash
curl -X POST -H "X-API-Key: $API_KEY" http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": ""}'
```

`422 Unprocessable Entity`:
```json
{"detail":[{"type":"string_too_short","loc":["body","name"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

- `422` is also returned for a missing or non-string `name`, malformed JSON, and a body sent without `Content-Type: application/json`.
- A name that already exists returns `409` with `{"detail":"Project name already exists"}`. The comparison is case-sensitive.
- The NUL character (`\u0000`) is rejected with `422` in all text fields, as PostgreSQL cannot store it.
- A name made only of spaces is accepted. A 100,000-character name is accepted too.
- Unknown or read-only fields (`id`, `status`) are silently ignored.
- If the database write fails for another reason, the response is `500` with `{"detail":"Database Error"}`. A failing `GET` returns a plain-text `500 Internal Server Error`.

### `GET /projects/{id}`: read one project

```bash
curl -H "X-API-Key: $API_KEY" http://localhost:8000/projects/1
```

`200 OK` with the project.

### `PATCH /projects/{id}`: change a project

```bash
curl -X PATCH -H "X-API-Key: $API_KEY" http://localhost:8000/projects/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "archived"}'
```

`200 OK` with the updated project.

- `name`, `description` and `status` can be changed. Fields you leave out stay as they are; other fields are ignored.
- `"description": null` clears the description.
- An empty or `null` `name` or `status` returns `422`.
- A name used by another project returns `409`.

### `DELETE /projects/{id}`: delete a project

```bash
curl -X DELETE -H "X-API-Key: $API_KEY" http://localhost:8000/projects/1
```

`204 No Content` with an empty body.

### Errors for `/projects/{id}`

An unknown ID returns `404` with `{"detail":"Project not found"}`. An ID that is not an integer, or is outside -2147483648 to 2147483647, returns `422`.

### Generated documentation

FastAPI serves these automatically.

```bash
curl http://localhost:8000/openapi.json
```

Browser views: `http://localhost:8000/docs` and `http://localhost:8000/redoc`.

---

## 🚫 What the API cannot do

- `PUT` or `DELETE` on `/projects` returns `405`.
- One shared key: no users, roles or rate limiting. `/health`, `/docs`, `/redoc` and `/openapi.json` are public.
- No CORS headers, so browser apps on another origin cannot call it.
- `/` returns `404`.

---

## 🧪 Tests and CI

```bash
pip install -r requirements-dev.txt
docker exec nexus-postgres createdb -U postgres nexus_test
python -m pytest
```

Run this after `prisma generate` (or `prisma db push`). The tests use `TEST_DATABASE_URL` (default `postgresql://postgres@127.0.0.1:5433/nexus_test`) and ignore `DATABASE_URL`. **They delete all projects** before each test, so they only accept a local database whose name ends in `_test`.

The GitHub Actions workflow starts a PostgreSQL service, installs dependencies, generates the Prisma client, runs a flake8 check for syntax errors and undefined names, runs the tests, and smoke-tests a started server with a random key. It needs no repository secret and does not deploy anything.

---

## 🤝 Contributing
Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-idea`)
3. Commit your changes (`git commit -m 'feat: add your idea'`)
4. Push to the branch (`git push origin feature/your-idea`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License.

---

## 👤 Author

JuNe aka RainbowDev (@junesdream)
AI Systems • Software Development • Electronic Music

---

## ✅ Works

- Create, list, read, update and delete projects, including input validation
- Unique names
- API key protection for `/projects`, health check
- `/docs`, `/redoc`, `/openapi.json`
- PostgreSQL storage, deployable with `render.yaml`

## ❌ Missing

- Pagination, filtering, sorting
- Trimmed names, length limits, a fixed set of `status` values
- User accounts, rate limiting, CORS
- Migrations (schema changes are applied with `db push`)
- Pinned dependency versions
