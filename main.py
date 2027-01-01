import logging
from datetime import datetime
from fastapi import FastAPI, HTTPException, Path
from prisma import Prisma
from prisma.errors import UniqueViolationError
from pydantic import BaseModel, Field, field_validator
from typing import Annotated, List, Optional
from contextlib import asynccontextmanager

# 1. Logging Setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nexus-api")

# initialize DB client and API app
db = Prisma()

# manage DB connection lifecycle (startup / shutdown)
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Connecting to DB...")
    await db.connect()
    yield
    logger.info("Disconnecting DB...")
    await db.disconnect()
# initialize DB client and API app
app = FastAPI(lifespan=lifespan)

# request schema for creating a project (input validation)
class ProjectCreate(BaseModel):
    """Data model for creating a new project."""
    name: str = Field(..., min_length=1, description="The unique name of the project")
    description: Optional[str] = Field(None, description="Optional project details")

# request schema for partial updates: only fields that were sent are changed
class ProjectUpdate(BaseModel):
    """Data model for updating a project."""
    name: Optional[str] = Field(None, min_length=1)
    description: Optional[str] = None
    status: Optional[str] = Field(None, min_length=1)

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

# the upper bound is the largest value of a Prisma Int
ProjectId = Annotated[int, Path(le=2**31 - 1)]

def not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Project not found")

def name_taken() -> HTTPException:
    return HTTPException(status_code=409, detail="Project name already exists")

# fetch all projects from DB
@app.get("/projects", response_model=List[ProjectResponse])
async def get_projects():
    projects = await db.project.find_many()
    return [p.model_dump() for p in projects]

# create new project entry in DB
@app.post("/projects", response_model=ProjectResponse, status_code=201)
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
    except Exception as e:
        logger.error(f"Error creating project: {e}")
        raise HTTPException(status_code=500, detail="Database Error")

# fetch a single project
@app.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: ProjectId):
    project = await db.project.find_unique(where={'id': project_id})
    if project is None:
        raise not_found()
    return project.model_dump()

# change some fields of a project
@app.patch("/projects/{project_id}", response_model=ProjectResponse)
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
@app.delete("/projects/{project_id}", status_code=204)
async def delete_project(project_id: ProjectId):
    if await db.project.delete(where={'id': project_id}) is None:
        raise not_found()
