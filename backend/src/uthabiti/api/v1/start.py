"""Placeholder identity API.

The routes match the platform contract. Each one validates its input and
answers that the handler is not built yet. Run this file to serve the API
on http://127.0.0.1:8000.
"""

import json
import logging
import time
import uuid
from enum import Enum

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

log = logging.getLogger("uthabiti")


class Application(str, Enum):
    mama_plus = "mama-plus"
    collaborative_circle = "collaborative-circle"
    network_for_women = "network-for-women"
    network = "network"


class RegisterBody(BaseModel):
    email: str | None = None
    phone: str | None = None
    password: str = Field(min_length=1)
    name: str | None = None
    application: Application


class LoginBody(BaseModel):
    identifier: str = Field(min_length=1)
    password: str = Field(min_length=1)
    application: Application


class RefreshBody(BaseModel):
    refresh_token: str = Field(min_length=1)


class RevokeBody(BaseModel):
    refresh_token: str = Field(min_length=1)


class MembershipBody(BaseModel):
    application: Application
    role: str = Field(min_length=1)


class MembershipUpdate(BaseModel):
    role: str | None = None
    status: str | None = None


class SessionRevokeBody(BaseModel):
    application: Application | None = None


def placeholder(detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={"status": "placeholder", "detail": detail},
    )


app = FastAPI(
    title="Uthabiti Identity",
    version="0.0.0",
    description="Placeholder for the shared login used by Mama Plus, Collaborative SACCO, Network for Women, and the Caregiver Network.",
)


@app.middleware("http")
async def request_log(request: Request, call_next):
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    log.info(
        json.dumps(
            {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            }
        )
    )
    response.headers["X-Request-Id"] = request_id
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/.well-known/jwks.json")
def jwks() -> JSONResponse:
    return placeholder("RS256 public keys are not issued yet.")


@app.post("/api/v1/register")
def register(_: RegisterBody) -> JSONResponse:
    return placeholder("Registration is not implemented yet.")


@app.post("/api/v1/login")
def login(_: LoginBody) -> JSONResponse:
    return placeholder("Login is not implemented yet.")


@app.post("/api/v1/applications/{slug}/join")
def join(slug: Application) -> JSONResponse:
    return placeholder(f"Joining {slug.value} is not implemented yet.")


@app.get("/api/v1/me")
def me() -> JSONResponse:
    return placeholder("The current person is not available yet.")


@app.post("/api/v1/token/refresh")
def refresh(_: RefreshBody) -> JSONResponse:
    return placeholder("Refresh token rotation is not implemented yet.")


@app.post("/api/v1/token/revoke")
def revoke(_: RevokeBody) -> JSONResponse:
    return placeholder("Session revoke is not implemented yet.")


@app.post("/api/v1/sessions/revoke-all")
def revoke_all() -> JSONResponse:
    return placeholder("Revoking every session is not implemented yet.")


@app.get("/api/v1/admin/people")
def list_people() -> JSONResponse:
    return placeholder("The people list is not implemented yet.")


@app.get("/api/v1/admin/people/{person_id}")
def read_person(person_id: str) -> JSONResponse:
    return placeholder(f"Person {person_id} is not available yet.")


@app.post("/api/v1/admin/people/{person_id}/memberships")
def grant_membership(person_id: str, _: MembershipBody) -> JSONResponse:
    return placeholder(f"Granting a membership for {person_id} is not implemented yet.")


@app.patch("/api/v1/admin/people/{person_id}/memberships/{slug}")
def update_membership(person_id: str, slug: Application, _: MembershipUpdate) -> JSONResponse:
    return placeholder(f"Updating {slug.value} for {person_id} is not implemented yet.")


@app.post("/api/v1/admin/people/{person_id}/sessions/revoke")
def revoke_person_sessions(person_id: str, _: SessionRevokeBody | None = None) -> JSONResponse:
    return placeholder(f"Ending sessions for {person_id} is not implemented yet.")


@app.get("/api/v1/admin/applications")
def list_applications() -> dict[str, list[str]]:
    return {"applications": [item.value for item in Application]}


@app.get("/api/v1/admin/audit")
def audit() -> JSONResponse:
    return placeholder("The audit log is not implemented yet.")


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host="127.0.0.1", port=8000)
