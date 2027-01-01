# 🤖 nexus-data-api

A small HTTP API built with FastAPI and Prisma Client Python that **creates and lists projects** in a SQLite database. It has two endpoints; there is no update, delete or authentication.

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

### 3. Start the application
```bash
uvicorn main:app --reload
```

The API then listens on `http://localhost:8000`.

## 📦 Docker

```bash
docker build -t nexus-data-api .
docker run -p 8000:8000 -v nexus-data:/app/data nexus-data-api
```

The container creates or updates the tables on start. If a schema change would drop data, it exits with an error instead. The database is stored at `file:/app/data/nexus.db`; override it with `-e DATABASE_URL=file:/path/to/file.db` and mount a volume at that directory.

---

## 📡 Endpoints

A project has these fields:

| Field | Type | Set by |
|---|---|---|
| `id` | integer | database (auto-increment) |
| `name` | string | client, required, at least 1 character |
| `description` | string or `null` | client, optional |
| `status` | string | always `"active"`; the API cannot change it |
| `createdAt` | timestamp (UTC) | database |

### `GET /projects`: list all projects

```bash
curl http://localhost:8000/projects
```

`200 OK`, an empty database returns `[]`:
```json
[{"id":1,"name":"Nexus","description":"Data API","status":"active","createdAt":"2027-01-01T01:36:46.640000+00:00"}]
```

- Always returns every project. There is no pagination, filtering or sorting; query parameters such as `?limit=1` are ignored.
- The query does not specify an order.

### `POST /projects`: create a project

```bash
curl -X POST http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "Nexus", "description": "Data API"}'
```

`200 OK` (not `201`):
```json
{"id":1,"name":"Nexus","description":"Data API","status":"active","createdAt":"2027-01-01T01:36:46.640000Z"}
```

Without a description:
```bash
curl -X POST http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "Nexus"}'
```

Invalid input, for example an empty name:
```bash
curl -X POST http://localhost:8000/projects \
  -H "Content-Type: application/json" \
  -d '{"name": ""}'
```

`422 Unprocessable Entity`:
```json
{"detail":[{"type":"string_too_short","loc":["body","name"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

- `422` is also returned for a missing or non-string `name`, malformed JSON, and a body sent without `Content-Type: application/json`.
- Names are **not unique**: posting the same name twice creates two projects.
- A name made only of spaces is accepted. A 100,000-character name is accepted too.
- Unknown or read-only fields (`id`, `status`) are silently ignored.
- If the database write fails, the response is `500` with `{"detail":"Database Error"}`. A failing `GET` returns a plain-text `500 Internal Server Error`.
- `createdAt` ends in `Z` here but in `+00:00` in `GET /projects`. Both mean UTC.

### Generated documentation

FastAPI serves these automatically. The response schemas are empty because the endpoints declare no response model.

```bash
curl http://localhost:8000/openapi.json
```

Browser views: `http://localhost:8000/docs` and `http://localhost:8000/redoc`.

---

## 🚫 What the API cannot do

- Read, update or delete a single project: `/projects/1` returns `404`.
- `PUT` or `DELETE` on `/projects` returns `405`.
- No authentication: anyone who can reach the port can read and create projects.
- No CORS headers, so browser apps on another origin cannot call it.
- No health check endpoint (`/health` and `/` return `404`).

---

## 🧪 Tests and CI

```bash
pip install pytest httpx
python -m pytest
```

Run this after `prisma db push`. Each test uses its own temporary database. **Current result: 3 pass, 2 fail.** The failing tests compare the `POST` response with the `GET` response and trip over the `Z` / `+00:00` difference described above.

The GitHub Actions workflow installs dependencies, generates the Prisma client and runs a flake8 check for syntax errors and undefined names. It does not run the tests or deploy anything.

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

- `GET /projects` and `POST /projects`, including input validation
- `/docs`, `/redoc`, `/openapi.json`
- SQLite persistence in Docker across container re-creation
- Custom `DATABASE_URL` in Docker
- Container refuses a schema change that would drop data

## ❌ Missing

- Get one, update and delete a project
- Changing `status`
- Pagination, filtering, sorting
- Unique or trimmed names, length limits
- Authentication, CORS, health check
- Response models and a consistent timestamp format
- Two passing tests (see above); `pytest` and `httpx` in the requirements; tests in CI
- Pinned dependency versions
