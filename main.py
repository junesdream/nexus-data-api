import logging
import os
import secrets
from datetime import datetime
from fastapi import APIRouter, FastAPI, HTTPException, Path, Request, Security
from fastapi.routing import APIRoute
from fastapi.security import APIKeyHeader
from prisma import Prisma
from prisma.errors import UniqueViolationError
from pydantic import BaseModel, Field, field_validator
from typing import Annotated, List, Optional
from contextlib import asynccontextmanager

# 1. Logging Setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nexus-api")

# Neon suspends after 5 idle minutes and drops open connections, so idle ones are
# discarded before that; waking up can take longer than the default connect timeout
def with_connection_defaults(url: str) -> str:
    """Add connection settings to the database URL, keeping any that are already set."""
    for name, value in (("max_idle_connection_lifetime", 240), ("connect_timeout", 15)):
        if f"{name}=" not in url:
            url += f"{'&' if '?' in url else '?'}{name}={value}"
    return url

# initialize DB client and API app
database_url = os.environ.get("DATABASE_URL")
db = Prisma(datasource={"url": with_connection_defaults(database_url)}) if database_url else Prisma()

# manage DB connection lifecycle (startup / shutdown)
@asynccontextmanager
async def lifespan(app: FastAPI):
    # refuse to start without a key, so the API can never run unprotected
    api_key = os.environ.get("API_KEY")
    if not api_key:
        raise RuntimeError("API_KEY is not set")
    app.state.api_key = api_key
    logger.info("Connecting to DB...")
    await db.connect()
    yield
    logger.info("Disconnecting DB...")
    await db.disconnect()
# initialize DB client and API app
app = FastAPI(lifespan=lifespan)

# checks the key before the request body is read, so that a request
# without a valid key always gets 401, even if its body is broken
class ApiKeyRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def check_key_first(request: Request):
            # header values arrive latin-1 decoded; compare the raw bytes in constant time
            sent = request.headers.get("X-API-Key", "").encode("latin-1")
            if not secrets.compare_digest(sent, request.app.state.api_key.encode()):
                raise HTTPException(status_code=401, detail="Invalid or missing API key")
            return await handler(request)

        return check_key_first

# all project endpoints belong to this router; Security() only documents the header in /docs
projects = APIRouter(
    route_class=ApiKeyRoute,
    dependencies=[Security(APIKeyHeader(name="X-API-Key", auto_error=False))],
)

# PostgreSQL cannot store the NUL character
NO_NUL = r"^[^\x00]*$"

# request schema for creating a project (input validation)
class ProjectCreate(BaseModel):
    """Data model for creating a new project."""
    name: str = Field(..., min_length=1, pattern=NO_NUL, description="The unique name of the project")
    description: Optional[str] = Field(None, pattern=NO_NUL, description="Optional project details")

# request schema for partial updates: only fields that were sent are changed
class ProjectUpdate(BaseModel):
    """Data model for updating a project."""
    name: Optional[str] = Field(None, min_length=1, pattern=NO_NUL)
    description: Optional[str] = Field(None, pattern=NO_NUL)
    status: Optional[str] = Field(None, min_length=1, pattern=NO_NUL)

    # name and status may be left out, but the database does not allow null
    @field_validator("name", "status")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("must not be null")
        return value

# response schema shared by all endpoints, so every field is serialized the same way
class ProjectResponse(BaseModel):
    """A project as returned by the API."""
    id: int
    name: str
    description: Optional[str]
    status: str
    createdAt: datetime

# the bounds of a Prisma Int
ProjectId = Annotated[int, Path(ge=-(2**31), le=2**31 - 1)]

def not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Project not found")

def name_taken() -> HTTPException:
    return HTTPException(status_code=409, detail="Project name already exists")

# fetch all projects from DB
@projects.get("/projects", response_model=List[ProjectResponse])
async def get_projects():
    found = await db.project.find_many(order={'id': 'asc'})
    return [p.model_dump() for p in found]

# create new project entry in DB
@projects.post("/projects", response_model=ProjectResponse, status_code=201)
async def create_project(project: ProjectCreate):
    """Create a new project entry."""
    logger.info(f"Creating project: {project.name}")
    try:
        new_project = await db.project.create(
            data={'name': project.name, 'description': project.description}
        )
        return new_project.model_dump()
    except UniqueViolationError:
        raise name_taken()
    except Exception:
        logger.exception("Error creating project")
        raise HTTPException(status_code=500, detail="Database Error")

# fetch a single project
@projects.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: ProjectId):
    project = await db.project.find_unique(where={'id': project_id})
    if project is None:
        raise not_found()
    return project.model_dump()

# change some fields of a project
@projects.patch("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: ProjectId, changes: ProjectUpdate):
    data = changes.model_dump(exclude_unset=True)
    if not data:
        return await get_project(project_id)
    try:
        project = await db.project.update(where={'id': project_id}, data=data)
    except UniqueViolationError:
        raise name_taken()
    if project is None:
        raise not_found()
    return project.model_dump()

# remove a project
@projects.delete("/projects/{project_id}", status_code=204)
async def delete_project(project_id: ProjectId):
    if await db.project.delete(where={'id': project_id}) is None:
        raise not_found()

app.include_router(projects)

# liveness check without a key; does not touch the database
@app.get("/health")
async def health():
    return {"status": "ok"}
