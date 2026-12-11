"""Per-run manifest: what was asked, what the API returned, and every session."""

from __future__ import annotations

import json
import platform
import subprocess
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from bench.config import ROOT, sha256_bytes, sha256_file

SDKS = ("google-genai", "anthropic", "openai", "google-auth", "datasets", "numpy", "scipy")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def git_state() -> dict:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def prereg_sha256() -> str:
    """sha256 of the committed PREREG.md; refuses an uncommitted or edited one."""
    path = ROOT / "PREREG.md"
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "PREREG.md"], cwd=ROOT,
                             capture_output=True).returncode == 0
    changed = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "PREREG.md"], cwd=ROOT).returncode != 0
    if not path.exists() or not tracked or changed:
        raise RuntimeError("PREREG.md must be committed and unchanged before any scored run")
    return sha256_file(path)


def settings_sha256(settings: dict) -> str:
    return sha256_bytes(json.dumps(settings, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def new_manifest(run_id: str, settings: dict, extra: dict) -> dict:
    return {
        "run_id": run_id,
        "settings": settings,
        "settings_sha256": settings_sha256(settings),
        "python": platform.python_version(),
        "sdk_versions": {name: version(name) for name in SDKS},
        "created": utc_now(),
        "sessions": [],
        "returned_model_ids": [],
        **extra,
    }


def load_or_create(path: Path, run_id: str, settings: dict, extra: dict) -> dict:
    """Mixed settings under one run_id are refused (guide 1.8)."""
    if path.exists():
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest["settings_sha256"] != settings_sha256(settings):
            raise RuntimeError(
                f"{run_id}: settings differ from the existing manifest; refusing to mix settings. "
                f"Use a new run id or remove {path.parent} if nothing in it was scored."
            )
        return manifest
    return new_manifest(run_id, settings, extra)


def save(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
