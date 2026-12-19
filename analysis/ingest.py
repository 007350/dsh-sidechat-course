"""Read only the published numeric fields. Importing this module does no I/O."""
import csv
import json
from pathlib import Path
import re

from .models import qwerty


def flag(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in ("true", "false", "1", "0"):
        return normalized in ("true", "1")
    raise ValueError(f"invalid boolean {value!r}")


def number(value, cast=int):
    if value is None or value == "":
        return None
    if isinstance(value, bool) or (cast is int and not re.fullmatch(r"-?\d+", str(value))):
        raise ValueError(f"invalid number {value!r}")
    return cast(value)


def sequence(value):
    if isinstance(value, str):
        return value.split(">") if value else []
    return value


def common(row):
    return dict(strategy=row["strategy"], attempt=number(row.get("attempt", 1)),
                correct_fields=number(row.get("correctFields")),
                total_fields=number(row.get("totalFields")),
                requests=number(row.get("modelRequests")),
                cached=number(row.get("cacheReadTokens")),
                written=number(row.get("cacheWriteTokens")),
                output=number(row.get("outputTokens")),
                tokens=number(row.get("totalTokens")))


def phase_one(row):
    question = row["id"].removesuffix("-" + row["strategy"])
    return qwerty(1, row["phase"], question, number(row.get("round", 1)),
                  **common(row), correct=flag(row.get("fullyCorrect")),
                  recent=number(row.get("recentCalls")), search=number(row.get("searchCalls")),
                  detail=number(row.get("detailCalls")), hint=flag(row.get("strongHint")),
                  uncached=number(row.get("inputTokens")),
                  latency_ms=number(row.get("totalLatencyMs"), float),
                  synced=number(row.get("syncedUserMessages")),
                  omitted=number(row.get("omittedUserMessages")))


def dynamic(row):
    """Derive strict eligibility, keeping excluded rounds for descriptive analysis."""
    running = flag(row.get("parentRunning"))
    growth = flag(row.get("roundPreGrowth"))
    start = number(row.get("parentRevisionAtSend"))
    end = number(row.get("parentRevisionAfterRound"))
    reasons = []
    if not running:
        reasons.append("running_unconfirmed")
    if not growth:
        reasons.append("no_confirmed_pre_growth")
    if start is None or end is None or end <= start:
        reasons.append("no_confirmed_in_round_growth")
    return dict(strict=not reasons, exclusion=",".join(reasons) or None, running=running,
                before_growth=growth, revision=start, after=end, order=row.get("dispatchOrder"),
                build_ms=number(row.get("contextBuildMs"), float),
                full_reads=number(row.get("automaticFullReads")),
                cache_hit_inferred=flag(row.get("sharedCacheHit")))


def phase_two(row):
    exp, question = row["experiment"], row["questionId"]
    calls = sequence(row.get("lookupSequence"))
    extras = {}
    if calls is not None:
        if any(c not in ("recent", "search", "detail") for c in calls):
            raise ValueError("unknown lookup mode")
        extras.update({k: calls.count(k) for k in ("recent", "search", "detail")})
    if exp == "E9":
        extras.update(dynamic(row))
    timing = row.get("timing")
    if timing and calls:
        if isinstance(timing, str):
            timing = json.loads(timing)
        searches = [t for mode, t in zip(calls, timing, strict=True) if mode == "search"]
        if len(searches) > 1:
            extras["search_same_step"] = len({t["step"] for t in searches}) == 1
            extras["search_overlap"] = any(b["start"] < a["end"]
                                           for a, b in zip(searches, searches[1:]))
    no = re.search(r"-Q(\d+)", question)
    default_round = int(no[1]) if exp == "E9" and no else 1
    return qwerty(2, exp, question, number(row.get("round", default_round)),
                  **common(row), **extras, correct=flag(row.get("answerCorrect")),
                  supported=flag(row.get("evidenceSupported")), source=row.get("evidenceClass") or None,
                  hint=flag(row.get("strongHintTriggered")), new_tools=number(row.get("newToolEventCount")),
                  uncached=number(row.get("uncachedInputTokens")),
                  latency_ms=number(row.get("latencyMs"), float),
                  synced=number(row.get("deltaSyncedMessages")),
                  omitted=number(row.get("deltaOmittedMessages")))


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix == ".csv":
            return list(csv.DictReader(stream))
        return json.load(stream)


def load(data):
    """Only corresponding phase exports are observations. Never ingest the cost ledger as answers."""
    index = {}
    for phase, convert in (("phase1", phase_one), ("phase2", phase_two)):
        for ext in ("json", "csv"):
            path = Path(data) / f"{phase}.{ext}"
            if not path.exists():
                continue
            for n, row in enumerate(read_rows(path), 1):
                if row.get("kind") in ("main", "sidechat-initialization", "title"):
                    continue
                try:
                    obs = convert(row)
                    if index.setdefault(obs.key, obs) != obs:
                        raise ValueError(f"conflicting duplicate {obs.key}")
                except (KeyError, ValueError, TypeError) as err:
                    raise ValueError(f"{path.name} row {n}: {err}") from err
    if not index:
        raise ValueError("no formal observations found")
    return sorted(index.values(), key=lambda x: (x.stage, int(x.experiment[1:]), x.key))
