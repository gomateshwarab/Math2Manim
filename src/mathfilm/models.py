"""Typed contracts and file names for one run."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SCENE_FILE = "scene.py"
MANIFEST_FILE = "manifest.json"
REQUEST_FILE = "request.json"
VALIDATION_FILE = "validation.json"
MEDIA_DIR = "media"

Quality = Literal["l", "m", "h", "p", "k"]


class RunRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=12_000)
    render: bool = False
    quality: Quality = "l"
    max_repairs: int = Field(default=2, ge=0, le=5)
    offline: bool = False
    companions: list[str] = Field(default_factory=lambda: ["lean"])


class CompanionResult(BaseModel):
    """Outcome of one companion (for example the Lean file). Never fails the film."""

    status: Literal["passed", "static_only", "failed"]
    artifact: str
    notes: str
    repairs: int = 0
    failures: list[str] = Field(default_factory=list)
    build: dict = Field(default_factory=dict)
    error: str | None = None


class RunManifest(BaseModel):
    run_id: str
    prompt: str
    model: str
    offline: bool
    status: Literal["running", "completed", "failed"] = "running"
    created_utc: str
    completed_utc: str | None = None
    stages: list[str] = Field(default_factory=list)
    repairs: int = 0
    scene_name: str | None = None
    video_path: str | None = None
    companions: dict[str, CompanionResult] = Field(default_factory=dict)
    error: str | None = None
