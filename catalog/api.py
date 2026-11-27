"""
DevForge's service catalog (DF-01): register a service by its catalog-info.yaml; discover services by owner, type,
lifecycle or text.

    python -m uvicorn catalog.api:app --port 7007

Descriptors are Backstage's format (backstage.io/v1alpha1, kind Component), so the file every generated service already
carries is what Backstage would read if it replaces this later. Owners are checked against the org model in
catalog/org.yaml: an entry naming a team that does not exist is refused, because a service nobody owns is exactly the gap
a catalog is there to close.
"""

import contextlib
import json
import os
import pathlib
import re
import sqlite3
import threading

import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from scaffolder.scaffold import generate
from scorecard import scorecard as checks

ROOT = pathlib.Path(__file__).resolve().parent
DATABASE = pathlib.Path(os.environ.get("DEVFORGE_CATALOG_DB", ROOT / "catalog.db"))
# Where self-service puts a new service's files (DF-20): the same gitignored directory the command line uses.
GENERATED = pathlib.Path(os.environ.get("DEVFORGE_GENERATED", ROOT.parent / "generated"))
NAME = re.compile(r"[a-z][a-z0-9-]{2,39}")
LIFECYCLES = ("experimental", "production", "deprecated")
SCHEMA = """
    CREATE TABLE IF NOT EXISTS components (
        name          TEXT PRIMARY KEY,
        owner         TEXT NOT NULL,
        type          TEXT NOT NULL,
        lifecycle     TEXT NOT NULL,
        description   TEXT NOT NULL,
        descriptor    TEXT NOT NULL,
        registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
"""

app = FastAPI(title="DevForge catalog", version="0.1.0")


@contextlib.contextmanager
def catalog():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    try:
        with connection:  # commits on success, rolls back on an exception
            connection.execute(SCHEMA)
            yield connection
    finally:
        connection.close()


def teams() -> dict[str, str]:
    with (ROOT / "org.yaml").open(encoding="utf-8") as file:
        return {doc["metadata"]["name"]: doc["metadata"].get("description", "")
                for doc in yaml.safe_load_all(file) if doc and doc.get("kind") == "Group"}


def validate(text: str) -> dict:
    """The descriptor as Backstage defines it, with the fields a catalog cannot do without. Every problem is reported at
    once, so a team fixes its file in one pass rather than one error at a time."""
    try:
        # safe_load: a descriptor is data from outside the platform, never an instruction to build Python objects.
        descriptor = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise HTTPException(422, [f"not valid YAML: {error}"])
    if not isinstance(descriptor, dict):
        raise HTTPException(422, ["not a descriptor: expected a YAML mapping"])

    metadata, spec = descriptor.get("metadata") or {}, descriptor.get("spec") or {}
    problems = []
    if descriptor.get("apiVersion") != "backstage.io/v1alpha1":
        problems.append("apiVersion must be backstage.io/v1alpha1")
    if descriptor.get("kind") != "Component":
        problems.append("kind must be Component")
    if not NAME.fullmatch(str(metadata.get("name", ""))):
        problems.append("metadata.name must be lowercase-kebab, 3-40 characters")
    if spec.get("owner") not in teams():
        problems.append(f"spec.owner {spec.get('owner')!r} is not a team in catalog/org.yaml")
    if not spec.get("type"):
        problems.append("spec.type is missing")
    if spec.get("lifecycle") not in LIFECYCLES:
        problems.append(f"spec.lifecycle must be one of {', '.join(LIFECYCLES)}")
    if problems:
        raise HTTPException(422, problems)
    return descriptor


@app.post("/entities")
async def register(request: Request) -> dict:
    """Registers a service from its catalog-info.yaml, sent as the request body. Registering the same name again updates
    the entry: a descriptor changes with its service, and the catalog follows it rather than piling up copies."""
    return store(validate((await request.body()).decode("utf-8", "replace")))


def store(descriptor: dict) -> dict:
    metadata, spec = descriptor["metadata"], descriptor["spec"]
    with catalog() as connection:
        known = connection.execute("SELECT 1 FROM components WHERE name = ?", (metadata["name"],)).fetchone()
        connection.execute(
            "INSERT INTO components (name, owner, type, lifecycle, description, descriptor) VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT (name) DO UPDATE SET owner = excluded.owner, type = excluded.type,"
            " lifecycle = excluded.lifecycle, description = excluded.description, descriptor = excluded.descriptor,"
            " registered_at = CURRENT_TIMESTAMP",
            (metadata["name"], spec["owner"], spec["type"], spec["lifecycle"], metadata.get("description") or "",
             json.dumps(descriptor)))
    return {"name": metadata["name"], "result": "updated" if known else "registered"}


@app.get("/entities")
def discover(owner: str | None = None, type: str | None = None, lifecycle: str | None = None,
             q: str | None = None) -> list[dict]:
    """Services, filtered by any of owner, type and lifecycle, and by text in the name or description."""
    clauses, params = [], []
    for column, value in (("owner", owner), ("type", type), ("lifecycle", lifecycle)):
        if value:
            clauses.append(f"{column} = ?")
            params.append(value)
    if q:
        clauses.append("(name LIKE ? OR description LIKE ?)")
        params += [f"%{q}%", f"%{q}%"]
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with catalog() as connection:
        rows = connection.execute(
            f"SELECT name, owner, type, lifecycle, description, registered_at FROM components{where} ORDER BY name",
            params).fetchall()
    return [dict(row) for row in rows]


@app.get("/entities/{name}")
def entity(name: str) -> dict:
    with catalog() as connection:
        row = connection.execute("SELECT descriptor, registered_at FROM components WHERE name = ?", (name,)).fetchone()
    if row is None:
        raise HTTPException(404, f"no service called {name} in the catalog")
    return {"descriptor": json.loads(row["descriptor"]), "registered_at": row["registered_at"]}


@app.get("/teams")
def list_teams() -> list[dict]:
    return [{"name": name, "description": description} for name, description in teams().items()]


class NewService(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9-]{2,39}$")
    owner: str
    # One line and no double quotes: the scaffolder renders it inside a quoted YAML string.
    description: str = Field(min_length=1, max_length=200, pattern=r'^[^"\r\n]+$')


# ponytail: one lock for one API process, so two identical requests cannot both pass the "already exists" check. Several
# processes would need the check and the registration in one database transaction instead.
creating = threading.Lock()


@app.post("/services", status_code=201)
def create_service(service: NewService) -> dict:
    """Self-service (DF-20): a service from the golden path, registered in the catalog and scored, in one request - the
    step that used to wait for a platform engineer."""
    if service.owner not in teams():
        raise HTTPException(422, [f"owner {service.owner!r} is not a team in catalog/org.yaml"])

    with creating:
        target = GENERATED / service.name
        with catalog() as connection:
            taken = connection.execute("SELECT 1 FROM components WHERE name = ?", (service.name,)).fetchone()
        if taken or target.exists():
            # The command-line scaffolder regenerates in place; a portal must never replace someone's service.
            raise HTTPException(409, f"a service called {service.name} already exists")

        target, files = generate("java-service", service.name, service.owner, GENERATED,
                                 description=service.description)
        text = (target / "catalog-info.yaml").read_text(encoding="utf-8")
        result = store(validate(text))

    try:
        path = target.relative_to(ROOT.parent).as_posix()
    except ValueError:
        path = target.as_posix()
    return {
        "name": service.name,
        "owner": service.owner,
        "files": files,
        "path": path,
        "catalog": result["result"],
        # The checks that mean something before the first build: no jar to scan yet, and no traffic to measure.
        "scorecard": [{"check": name, "verdict": verdict, "detail": detail}
                      for name, (verdict, detail) in (("catalog", checks.catalog(target, text)),
                                                      ("docs", checks.docs(target, text)))],
    }


# The built portal (DF-20), served from the same origin as the API it calls. Mounted last, so the API's routes win.
PORTAL = ROOT.parent / "portal" / "dist"
if PORTAL.is_dir():
    app.mount("/", StaticFiles(directory=PORTAL, html=True), name="portal")
