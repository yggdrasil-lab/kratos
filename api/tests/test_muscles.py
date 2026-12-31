"""Tests for canonical 17-muscle taxonomy, validation, API/MCP, and backfill migration."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from typing import Any

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.training import (
    CANONICAL_MUSCLES,
    MAJOR_MUSCLES,
    MINOR_MUSCLES,
    TrainingValidationError,
    get_muscle_taxonomy,
    normalize_exercise_muscles,
    normalize_muscle_filter,
    normalize_muscle_list,
)

MCP_TOKEN = "test-secret-token"
MIGRATION_PATH = (
    Path(__file__).resolve().parent.parent
    / "alembic"
    / "versions"
    / "0005_canonical_muscle_taxonomy.py"
)

OBSERVED_DB_MUSCLES: dict[str, tuple[str, ...]] = {
    "Abdominals": ("abdominals",),
    "Abs": ("abdominals",),
    "Abductors": ("abductors",),
    "Adductors": ("adductors",),
    "Back (Lats/Rhomboids)": ("lats", "middle back"),
    "Biceps": ("biceps",),
    "Brachialis": ("biceps",),
    "Brachioradialis": ("forearms",),
    "Calves": ("calves",),
    "Chest": ("chest",),
    "Chest (Upper)": ("chest",),
    "Core": ("abdominals",),
    "Deltoids": ("shoulders",),
    "Delts": ("shoulders",),
    "External Rotators": ("shoulders",),
    "Forearms": ("forearms",),
    "Front Delts": ("shoulders",),
    "Glutes": ("glutes",),
    "Hamstrings": ("hamstrings",),
    "Lateral Deltoid": ("shoulders",),
    "Lats": ("lats",),
    "Lower Back": ("lower back",),
    "Mid Back": ("middle back",),
    "Mid-Back": ("middle back",),
    "Middle Back": ("middle back",),
    "Neck": ("neck",),
    "Obliques": ("abdominals",),
    "Pecs": ("chest",),
    "Quadriceps": ("quadriceps",),
    "Quads": ("quadriceps",),
    "Rear Delts": ("shoulders",),
    "Rhomboids": ("middle back",),
    "Scapula": ("middle back", "traps"),
    "Serratus Anterior": ("shoulders",),
    "Shoulders": ("shoulders",),
    "Shoulders (Rear/Mid/Front)": ("shoulders",),
    "Traps": ("traps",),
    "Traps (Lower/Mid)": ("traps",),
    "Triceps": ("triceps",),
    "Upper Back": ("middle back",),
    "Upper Chest": ("chest",),
}


def _load_migration() -> Any:
    spec = importlib.util.spec_from_file_location(
        "migration_0005_canonical_muscle_taxonomy", MIGRATION_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _mcp_call(
    client: TestClient, name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {MCP_TOKEN}",
        "Accept": "application/json, text/event-stream",
    }
    response = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        },
    )
    assert response.status_code == 200
    return response.json()


def test_canonical_taxonomy_sets_and_tiers() -> None:
    assert len(CANONICAL_MUSCLES) == 17
    assert list(CANONICAL_MUSCLES) == sorted(CANONICAL_MUSCLES)
    assert len(MAJOR_MUSCLES) == 8
    assert len(MINOR_MUSCLES) == 9
    assert MAJOR_MUSCLES.isdisjoint(MINOR_MUSCLES)
    assert MAJOR_MUSCLES | MINOR_MUSCLES == set(CANONICAL_MUSCLES)

    taxonomy = get_muscle_taxonomy()
    assert len(taxonomy) == 17
    assert {item["name"] for item in taxonomy} == set(CANONICAL_MUSCLES)
    for item in taxonomy:
        expected_tier = "major" if item["name"] in MAJOR_MUSCLES else "minor"
        assert item["tier"] == expected_tier


@pytest.mark.parametrize("raw,expected", list(OBSERVED_DB_MUSCLES.items()))
def test_normalize_muscle_list_resolves_all_canonical_and_alias_strings(
    raw: str, expected: tuple[str, ...]
) -> None:
    assert normalize_muscle_list([raw]) == list(expected)


def test_deduplication_and_overlap_stripping() -> None:
    primary, secondary = normalize_exercise_muscles(
        ["Quads", "quadriceps", "Back (Lats/Rhomboids)", "Lats"],
        ["Middle Back", "Core", "Obliques", "Scapula", "Triceps"],
    )
    assert primary == ["quadriceps", "lats", "middle back"]
    assert secondary == ["abdominals", "traps", "triceps"]


@pytest.mark.parametrize("bad_label", ["Cardio", "Legs", "Arms", "Unknown", ""])
def test_invalid_labels_raise_validation_error(bad_label: str) -> None:
    with pytest.raises(TrainingValidationError) as exc_info:
        normalize_muscle_list([bad_label], field_name="primary_muscles")
    message = str(exc_info.value)
    assert "primary_muscles" in message
    assert "quadriceps" in message
    assert "shoulders" in message


def test_normalize_muscle_filter() -> None:
    assert normalize_muscle_filter("Quads") == "quadriceps"
    assert normalize_muscle_filter("  Mid-Back ") == "middle back"
    assert normalize_muscle_filter("Back (Lats/Rhomboids)") == "back (lats/rhomboids)"
    assert normalize_muscle_filter("Cardio") == "cardio"


def test_rest_get_muscles_endpoint_before_parameterized_route(
    client: TestClient,
) -> None:
    response = client.get("/exercises/muscles")
    assert response.status_code == 200
    body = response.json()
    assert len(body["muscles"]) == 17
    by_name = {item["name"]: item["tier"] for item in body["muscles"]}
    assert by_name["chest"] == "major"
    assert by_name["quadriceps"] == "major"
    assert by_name["triceps"] == "minor"
    assert by_name["neck"] == "minor"


def test_rest_create_and_patch_normalize_and_reject_invalid(
    client: TestClient,
) -> None:
    created = client.post(
        "/exercises",
        json={
            "name": "Cable Face Pull",
            "primary_muscles": ["Rear Delts", "Rhomboids"],
            "secondary_muscles": ["Shoulders", "Traps (Lower/Mid)", "Upper Back"],
        },
    )
    assert created.status_code == 201
    exercise = created.json()
    assert exercise["primary_muscles"] == ["shoulders", "middle back"]
    assert exercise["secondary_muscles"] == ["traps"]

    bad_create = client.post(
        "/exercises",
        json={"name": "Mystery Drill", "primary_muscles": ["Cardio"]},
    )
    assert bad_create.status_code == 422
    assert "Cardio" in bad_create.json()["detail"]

    patched = client.patch(
        f"/exercises/{exercise['id']}",
        json={"secondary_muscles": ["External Rotators", "Core"]},
    )
    assert patched.status_code == 200
    assert patched.json()["primary_muscles"] == ["shoulders", "middle back"]
    assert patched.json()["secondary_muscles"] == ["abdominals"]

    bad_patch = client.patch(
        f"/exercises/{exercise['id']}",
        json={"primary_muscles": ["Legs"]},
    )
    assert bad_patch.status_code == 422
    assert "Legs" in bad_patch.json()["detail"]

    filtered = client.get("/exercises", params={"muscle": "Front Delts"})
    assert [row["id"] for row in filtered.json()] == [exercise["id"]]


def test_mcp_create_and_update_validate_and_normalize(app_factory) -> None:
    settings = Settings(
        database_url=os.environ.get("KRATOS_DATABASE_URL", "postgresql://unused"),
        mcp_token=MCP_TOKEN,
    )
    with TestClient(app_factory(None, settings=settings)) as client:
        created = _mcp_call(
            client,
            "exercise_create",
            {
                "name": "Bulgarian Split Squat",
                "primary_muscles": ["Quads"],
                "secondary_muscles": ["Quadriceps", "Glutes"],
            },
        )
        assert not created["result"].get("isError", False)
        exercise = json.loads(created["result"]["content"][0]["text"])
        assert exercise["primary_muscles"] == ["quadriceps"]
        assert exercise["secondary_muscles"] == ["glutes"]

        invalid = _mcp_call(
            client,
            "exercise_create",
            {"name": "Rowing Sprint", "primary_muscles": ["Arms"]},
        )
        assert invalid["result"]["isError"] is True
        assert "Arms" in invalid["result"]["content"][0]["text"]

        bad_update = _mcp_call(
            client,
            "exercise_update",
            {"exercise_id": exercise["id"], "primary_muscles": ["Unknown"]},
        )
        assert bad_update["result"]["isError"] is True
        assert "Unknown" in bad_update["result"]["content"][0]["text"]


def test_migration_0005_normalizes_legacy_rows_and_overrides(engine) -> None:
    migration = _load_migration()
    assert len(migration.revision) <= 32
    assert migration.down_revision == "0004_workout_recommendation"

    assert migration.normalize_row_muscles("Badminton", ["Cardio"], ["Legs"]) == (
        ["quadriceps", "calves"],
        ["abdominals", "shoulders", "forearms"],
    )
    assert migration.normalize_row_muscles("Swimming", ["Full Body"], []) == (
        ["lats", "shoulders"],
        ["abdominals", "triceps", "quadriceps"],
    )
    assert migration.normalize_row_muscles("Swimming Lesson", ["Cardiovascular"], []) == (
        ["lats", "shoulders"],
        ["abdominals", "triceps", "quadriceps"],
    )
    assert migration.normalize_row_muscles(
        "Wall Slides", ["Scapula"], ["Serratus Anterior", "Traps"]
    ) == (["middle back", "traps"], ["shoulders"])

    with pytest.raises(ValueError, match="Mystery"):
        migration.normalize_row_muscles("Odd Move", ["Mystery"], [])

    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO exercise (name, primary_muscles, secondary_muscles) VALUES "
                "('Badminton', ARRAY['Cardio'], ARRAY['Legs']), "
                "('Swimming Lesson', ARRAY['Cardiovascular', 'Full Body'], ARRAY[]::text[]), "
                "('Wall Slides', ARRAY['Scapula'], ARRAY['Serratus Anterior', 'Traps'])"
            )
        )
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.upgrade()
            migration.downgrade()

        rows = {
            row.name: (row.primary_muscles, row.secondary_muscles)
            for row in conn.execute(
                text("SELECT name, primary_muscles, secondary_muscles FROM exercise")
            )
        }

    assert rows["Badminton"] == (
        ["quadriceps", "calves"],
        ["abdominals", "shoulders", "forearms"],
    )
    assert rows["Swimming Lesson"] == (
        ["lats", "shoulders"],
        ["abdominals", "triceps", "quadriceps"],
    )
    assert rows["Wall Slides"] == (["middle back", "traps"], ["shoulders"])
