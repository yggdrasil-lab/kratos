"""Canonical 17-muscle free-exercise-db taxonomy and normalization helpers."""

from __future__ import annotations

from collections.abc import Sequence

from app.training.errors import TrainingValidationError

CANONICAL_MUSCLES: tuple[str, ...] = (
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
)

MAJOR_MUSCLES: frozenset[str] = frozenset(
    {
        "chest",
        "lats",
        "middle back",
        "quadriceps",
        "hamstrings",
        "glutes",
        "shoulders",
        "abdominals",
    }
)

MINOR_MUSCLES: frozenset[str] = frozenset(CANONICAL_MUSCLES) - MAJOR_MUSCLES

_CANONICAL_SET: frozenset[str] = frozenset(CANONICAL_MUSCLES)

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


def _resolve_label(label: str) -> tuple[str, ...] | None:
    key = label.strip().lower()
    if key in _CANONICAL_SET:
        return (key,)
    return MUSCLE_ALIASES.get(key)


def normalize_muscle_list(
    raw: Sequence[str],
    *,
    field_name: str = "muscles",
) -> list[str]:
    """Normalize canonical and aliased muscle labels, failing loudly on unknowns."""
    resolved: list[str] = []
    seen: set[str] = set()
    invalid: list[str] = []

    for item in raw:
        mapped = _resolve_label(item)
        if mapped is None:
            invalid.append(item)
            continue
        for muscle in mapped:
            if muscle not in seen:
                seen.add(muscle)
                resolved.append(muscle)

    if invalid:
        allowed = ", ".join(CANONICAL_MUSCLES)
        bad = ", ".join(repr(label) for label in invalid)
        raise TrainingValidationError(
            f"Invalid {field_name}: {bad}. Allowed canonical muscles: {allowed}."
        )
    return resolved


def normalize_exercise_muscles(
    primary: Sequence[str],
    secondary: Sequence[str],
) -> tuple[list[str], list[str]]:
    """Normalize primary/secondary muscles and strip primary overlap from secondary."""
    norm_primary = normalize_muscle_list(primary, field_name="primary_muscles")
    norm_secondary = normalize_muscle_list(secondary, field_name="secondary_muscles")
    primary_set = set(norm_primary)
    filtered_secondary = [m for m in norm_secondary if m not in primary_set]
    return norm_primary, filtered_secondary


def normalize_muscle_filter(raw: str) -> str:
    """Resolve a single canonical/alias filter term for catalogue queries."""
    key = raw.strip().lower()
    if key in _CANONICAL_SET:
        return key
    mapped = MUSCLE_ALIASES.get(key)
    if mapped is not None and len(mapped) == 1:
        return mapped[0]
    return key


def get_muscle_taxonomy() -> list[dict[str, str]]:
    """Return the sorted 17-muscle taxonomy with major/minor tier classification."""
    return [
        {"name": muscle, "tier": "major" if muscle in MAJOR_MUSCLES else "minor"}
        for muscle in CANONICAL_MUSCLES
    ]
