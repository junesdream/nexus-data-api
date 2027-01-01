# 🤖 nexus-data-api

A small HTTP API built with FastAPI and Prisma Client Python that **creates, reads, updates and deletes projects** in a SQLite database. The project endpoints require an API key.

[![Python CI](https://github.com/junesdream/nexus-data-api/actions/workflows/ci.yml/badge.svg)](https://github.com/junesdream/nexus-data-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![Prisma](https://img.shields.io/badge/ORM-Prisma-2D3748)
![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688)

---

## 🛠️ Tech Stack

- 🐍 Python 3.11 (same as the `Dockerfile` and CI)
- 🚀 FastAPI
- 🔷 Prisma Client Python with SQLite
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
The database path is read from `DATABASE_URL`. Create a `.env` file in the project root; relative paths are resolved from the `prisma/` folder:
```
DATABASE_URL="file:./dev.db"
```

Create the tables and generate the Prisma client:
```bash
prisma db push
```

For a database created before `name` became unique, see [Upgrading an existing database](#upgrading-an-existing-database).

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

```bash
docker build -t nexus-data-api .
docker run -p 8000:8000 -e API_KEY -v nexus-data:/app/data nexus-data-api
```

`-e API_KEY` passes the variable from your shell into the container. Without it the container exits.

The container creates or updates the tables on start. If a schema change would drop data, it exits with an error instead. The database is stored at `file:/app/data/nexus.db`; override it with `-e DATABASE_URL=file:/path/to/file.db` and mount a volume at that directory.

### Upgrading an existing database

`name` is now unique. Prisma does not add a unique constraint without confirmation, so a container with a database from an earlier version **exits on start, even if all names are unique**. A local `prisma db push` stops the same way.

Back up the database, then confirm once. For Docker:
```bash
docker run --rm -v nexus-data:/app/data nexus-data-api \
  python -m prisma db push --skip-generate --accept-data-loss
```
Locally:
```bash
prisma db push --accept-data-loss
```

If the database contains duplicate names, this fails with `UNIQUE constraint failed: Project.name` and keeps all rows. Rename or remove the duplicates first. `--accept-data-loss` also confirms any other pending schema change, so only use it for this upgrade.

Until the upgrade has run, a locally started API does **not** reject duplicate names.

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
- The query does not specify an order.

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

An unknown ID returns `404` with `{"detail":"Project not found"}`. An ID that is not an integer, or is larger than 2147483647, returns `422`.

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
python -m pytest
```

Run this after `prisma generate` (or `prisma db push`). Each test uses its own temporary database.

The GitHub Actions workflow installs dependencies, generates the Prisma client, runs a flake8 check for syntax errors and undefined names, runs the tests, and smoke-tests a started server with a random key. It needs no repository secret and does not deploy anything.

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
- SQLite persistence in Docker across container re-creation

## ❌ Missing

- Pagination, filtering, sorting
- Trimmed names, length limits, a fixed set of `status` values
- User accounts, rate limiting, CORS
- Migrations (schema changes are applied with `db push`)
- Pinned dependency versions
