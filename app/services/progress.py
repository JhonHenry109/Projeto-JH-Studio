"""Cálculo de progresso por cenas e por cobertura temporal."""
from __future__ import annotations

import math

from ..models import SCENE_STATUSES


def _valid_interval(scene: dict) -> tuple[float, float] | None:
    try:
        start = float(scene.get("start_seconds"))
        end = float(scene.get("end_seconds"))
    except (TypeError, ValueError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def calculate_progress(scenes: list[dict], planned_duration_seconds: float | None) -> dict:
    """Calcula indicadores reais a partir das cenas informadas.

    - Progresso por cenas: cenas concluídas / total de cenas.
    - Progresso temporal: união dos intervalos válidos das cenas (limitada à duração
      planejada, quando existir) / duração planejada.
    - Cenas com intervalos inválidos não entram na cobertura temporal.
    """
    total = len(scenes)
    counts = {status: 0 for status in SCENE_STATUSES}
    valid_intervals: list[tuple[float, float]] = []
    for scene in scenes:
        status = scene.get("status")
        if status in counts:
            counts[status] += 1
        interval = _valid_interval(scene)
        if interval:
            valid_intervals.append(interval)
    completed = counts["concluida"]
    percent_count = round(completed / total * 100, 1) if total else None

    planned = None
    if planned_duration_seconds is not None:
        try:
            value = float(planned_duration_seconds)
            if math.isfinite(value) and value > 0:
                planned = value
        except (TypeError, ValueError):
            planned = None

    merged: list[list[float]] = []
    for start, end in sorted(valid_intervals):
        if merged and start <= merged[-1][1] + 1e-9:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    if planned is not None:
        clipped: list[list[float]] = []
        for start, end in merged:
            cs, ce = max(0.0, start), min(planned, end)
            if ce > cs:
                clipped.append([cs, ce])
        covered = sum(end - start for start, end in clipped)
        temporal_percent = round(covered / planned * 100, 1) if valid_intervals else None
    else:
        covered = sum(end - start for start, end in merged)
        temporal_percent = None

    return {
        "total_scenes": total,
        "completed_scenes": completed,
        "pending_scenes": total - completed,
        "percent_by_scenes": percent_count,
        "status_counts": counts,
        "planned_duration_seconds": planned,
        "covered_seconds": round(covered, 3),
        "temporal_percent": temporal_percent,
        "valid_interval_scenes": len(valid_intervals),
        "invalid_interval_scenes": total - len(valid_intervals),
    }
