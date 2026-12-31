"""Normalize exercise muscle arrays to canonical 17-muscle free-exercise-db vocabulary.

Revision ID: 0005_canonical_muscle_taxonomy
Revises: 0004_workout_recommendation
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0005_canonical_muscle_taxonomy"
down_revision: str | None = "0004_workout_recommendation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CANONICAL_MUSCLES: frozenset[str] = frozenset(
    {
        "abdominals",
        "abductors",
        "adductors",
        "biceps",
        "calves",
        "chest",
        "forearms",
        "glutes",
        "hamstrings",
        "lats",
        "lower back",
        "middle back",
        "neck",
        "quadriceps",
        "shoulders",
        "traps",
        "triceps",
    }
)

DROP_LEGACY_TAGS: frozenset[str] = frozenset(
    {"cardio", "cardiovascular", "full body"}
)

MUSCLE_ALIASES: dict[str, tuple[str, ...]] = {
    "core": ("abdominals",),
    "obliques": ("abdominals",),
    "abs": ("abdominals",),
    "brachialis": ("biceps",),
    "brachioradialis": ("forearms",),
    "chest (upper)": ("chest",),
    "upper chest": ("chest",),
    "pecs": ("chest",),
    "mid-back": ("middle back",),
    "mid back": ("middle back",),
    "upper back": ("middle back",),
    "rhomboids": ("middle back",),
    "back (lats/rhomboids)": ("lats", "middle back"),
    "quads": ("quadriceps",),
    "shoulders (rear/mid/front)": ("shoulders",),
    "front delts": ("shoulders",),
    "lateral deltoid": ("shoulders",),
    "rear delts": ("shoulders",),
    "external rotators": ("shoulders",),
    "delts": ("shoulders",),
    "deltoids": ("shoulders",),
    "serratus anterior": ("shoulders",),
    "traps (lower/mid)": ("traps",),
    "scapula": ("middle back", "traps"),
}

EXERCISE_OVERRIDES: dict[str, tuple[list[str], list[str]]] = {
    "badminton": (
        ["quadriceps", "calves"],
        ["abdominals", "shoulders", "forearms"],
    ),
    "swimming": (
        ["lats", "shoulders"],
        ["abdominals", "triceps", "quadriceps"],
    ),
    "swimming lesson": (
        ["lats", "shoulders"],
        ["abdominals", "triceps", "quadriceps"],
    ),
}


def _normalize_list(raw: Sequence[str] | None, *, name: str, field: str) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    invalid: list[str] = []

    for label in raw or ():
        key = label.strip().lower()
        if key in DROP_LEGACY_TAGS:
            continue
        if key in CANONICAL_MUSCLES:
            mapped: tuple[str, ...] | None = (key,)
        else:
            mapped = MUSCLE_ALIASES.get(key)
        if mapped is None:
            invalid.append(label)
            continue
        for muscle in mapped:
            if muscle not in seen:
                seen.add(muscle)
                result.append(muscle)

    if invalid:
        bad = ", ".join(repr(item) for item in invalid)
        raise ValueError(f"Unmapped {field} label(s) on exercise {name!r}: {bad}")
    return result


def normalize_row_muscles(
    name: str,
    primary: Sequence[str] | None,
    secondary: Sequence[str] | None,
) -> tuple[list[str], list[str]]:
    """Return canonical (primary, secondary) lists for an existing exercise row."""
    override = EXERCISE_OVERRIDES.get(name.strip().lower())
    if override is not None:
        return list(override[0]), list(override[1])
    norm_primary = _normalize_list(primary, name=name, field="primary_muscles")
    norm_secondary = _normalize_list(secondary, name=name, field="secondary_muscles")
    primary_set = set(norm_primary)
    return norm_primary, [m for m in norm_secondary if m not in primary_set]


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id, name, primary_muscles, secondary_muscles FROM exercise")
    ).fetchall()
    update_stmt = sa.text(
        "UPDATE exercise SET primary_muscles = :p, secondary_muscles = :s WHERE id = :id"
    )
    for row in rows:
        primary, secondary = normalize_row_muscles(
            row.name, row.primary_muscles, row.secondary_muscles
        )
        if primary != list(row.primary_muscles or ()) or secondary != list(
            row.secondary_muscles or ()
        ):
            bind.execute(
                update_stmt,
                {"id": row.id, "p": primary, "s": secondary},
            )


def downgrade() -> None:
    """No-op: muscle label normalization is irreversible without a DB backup."""
