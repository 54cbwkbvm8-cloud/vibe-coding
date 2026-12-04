"""Load DeepSeek pricing from an updatable JSON file and estimate input cost."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path


PRICING_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "deepseek_pricing.json"
)
BEIJING = timezone(timedelta(hours=8), name="Asia/Shanghai")


@dataclass(frozen=True)
class CostEstimate:
    cost_cny: float
    peak: bool
    rate_per_million: float
    currency: str
    note: str


@lru_cache(maxsize=1)
def load_pricing(path: str | None = None) -> dict:
    target = Path(path) if path else PRICING_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "models" not in data:
        raise ValueError("invalid pricing file")
    return data


def reload_pricing(path: str | None = None) -> dict:
    load_pricing.cache_clear()
    return load_pricing(path)


def _model_entry(pricing: dict, model: str) -> dict | None:
    for name, entry in pricing.get("models", {}).items():
        if name == model or model in entry.get("aliases", []):
            return entry
    return None


def _parse_time(value: str) -> time:
    hour, minute = value.split(":", 1)
    return time(int(hour), int(minute))


def is_peak(when: datetime | None = None,
            holiday: bool | None = None) -> bool:
    pricing = load_pricing()
    moment = when or datetime.now(tz=BEIJING)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=BEIJING)
    moment = moment.astimezone(BEIJING)
    if holiday is True:
        return False
    weekday = moment.weekday()
    current = moment.timetz().replace(tzinfo=None)
    for window in pricing.get("peak_windows", []):
        if weekday not in window.get("weekdays", []):
            continue
        start = _parse_time(window["start"])
        end = _parse_time(window["end"])
        if start <= current < end:
            return True
    return False


def estimate_input_cost(
    tokens: int,
    model: str = "deepseek-flash",
    *,
    when: datetime | None = None,
    holiday: bool | None = None,
    tier: str = "input_cache_miss",
) -> CostEstimate | None:
    """Estimate only the input side; output is intentionally not estimated."""

    if tokens <= 0:
        tokens = 0
    pricing = load_pricing()
    entry = _model_entry(pricing, model)
    if entry is None:
        return None
    prices = entry.get(tier) or entry.get("input_cache_miss")
    if not isinstance(prices, dict):
        return None
    peak = is_peak(when, holiday)
    rate = float(prices.get("peak" if peak else "idle", 0.0))
    return CostEstimate(
        cost_cny=tokens / 1_000_000 * rate,
        peak=peak,
        rate_per_million=rate,
        currency=str(pricing.get("currency", "CNY")),
        note=str(pricing.get("note", "估算，以官方为准")),
    )


def format_cost(estimate: CostEstimate) -> str:
    return f"¥{estimate.cost_cny:.4f}"