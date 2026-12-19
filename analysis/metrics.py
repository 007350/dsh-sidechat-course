"""Aggregate typed observations, never prompts, model events or spreadsheet rows."""
from collections import defaultdict
from statistics import mean

from .models import qwerty


def complete_sum(values):
    vals = list(values)
    return sum(vals) if vals and None not in vals else None


def summary(rows: list[qwerty]):
    if not all(isinstance(x, qwerty) for x in rows):
        raise TypeError("expected qwerty observations")
    # E4 is useful for traffic and latency, but has no project fact to score.
    facts = [x for x in rows if x.experiment != "E4"]
    scored = [x for x in facts if x.correct is not None]
    fields = [x for x in facts if None not in (x.correct_fields, x.total_fields)]
    evidence = [x for x in facts if x.supported is not None and x.correct is not None]
    latencies = [x.latency_ms for x in rows if x.latency_ms is not None]
    return dict(observations=len(rows), facts=len(facts), scored=len(scored),
                correct=complete_sum(x.correct for x in scored),
                field_rows=len(fields), correct_fields=complete_sum(x.correct_fields for x in fields),
                total_fields=complete_sum(x.total_fields for x in fields), evidence_n=len(evidence),
                supported_correct=complete_sum(x.supported and x.correct for x in evidence),
                hints=complete_sum(x.hint for x in rows), queries=complete_sum(x.queries for x in rows),
                requests=complete_sum(x.requests for x in rows), tokens=complete_sum(x.tokens for x in rows),
                latency_n=len(latencies), mean_ms=round(mean(latencies), 1) if latencies else None)


def strategies(observations: list[qwerty]):
    groups = defaultdict(list)
    for row in observations:
        groups[row.stage, row.strategy].append(row)
    return [dict(stage=k[0], strategy=k[1], **summary(groups[k])) for k in sorted(groups)]


def dynamics(observations: list[qwerty]):
    groups = defaultdict(list)
    for row in observations:
        if row.experiment == "E9":
            groups[row.question, row.round_no, row.attempt].append(row)
    rounds = []
    for key, rows in sorted(groups.items()):
        status = {(r.strict, r.exclusion, r.revision, r.after, r.before_growth, r.order) for r in rows}
        if len(status) != 1:
            raise ValueError(f"conflicting round metadata {key}")
        first = rows[0]
        item = dict(question=first.question, round=first.round_no, attempt=first.attempt,
                    start=first.revision, end=first.after, pre_growth=first.before_growth,
                    strict=first.strict, exclusion=first.exclusion, dispatch=first.order,
                    new_tools=first.new_tools)
        for x in rows:
            item[x.strategy + "_queries"] = x.queries
            item[x.strategy + "_hint"] = x.hint
            if x.strategy == "D":
                item.update(D_build_ms=x.build_ms, D_full_reads=x.full_reads,
                            D_cache_hit_inferred=x.cache_hit_inferred)
        rounds.append(item)
    comparison = []
    for scope in ["all", "strict"]:
        rows = [x for g in groups.values() for x in g if scope == "all" or x.strict]
        for strategy in sorted({r.strategy for r in rows}):
            subset = [x for x in rows if x.strategy == strategy]
            comparison.append(dict(scope=scope, strategy=strategy, **summary(subset)))
    return rounds, comparison


COST_FIELDS = ("requests", "titles", "uncached", "cached", "written", "output", "tokens")


def costs(observations: list[qwerty], ledger):
    """The first archive does not distinguish title requests. Preserve that unknown."""
    buckets = defaultdict(list)
    for row in observations:
        buckets[row.stage, "formal"].append(
            (row.requests, None if row.stage == 1 else 0,
             row.uncached, row.cached, row.written, row.output, row.tokens))
    ids = set()
    for r in ledger.get("overhead", []):
        key = r["stage"], r["ref"]
        if key in ids:
            raise ValueError(f"duplicate overhead {key}")
        ids.add(key)
        if r["scope"] not in ("main_init", "side_init", "main_work"):
            raise ValueError("unexpected overhead category")
        values = tuple(r.get(k) for k in ("requests", "titles", "inputTokens", "cacheReadTokens",
                                           "cacheWriteTokens", "outputTokens", "totalTokens"))
        if any(v is not None and (type(v) is not int or v < 0) for v in values):
            raise ValueError(f"invalid overhead count {key}")
        if None not in values[2:] and sum(values[2:6]) != values[6]:
            raise ValueError(f"invalid overhead tokens {key}")
        buckets[r["stage"], r["scope"]].append(values)
    output, budgets = [], {}
    for stage in sorted({s for s, _ in buckets}):
        pool = []
        for scope in ("main_init", "side_init", "main_work", "formal", "total"):
            samples = pool if scope == "total" else buckets.get((stage, scope), [])
            if not samples:
                continue
            if scope != "total":
                pool.extend(samples)
            totals = dict(zip(COST_FIELDS, map(complete_sum, zip(*samples))))
            observed = totals["requests"]
            if observed is not None and stage == 2:
                observed = complete_sum([observed, totals["titles"]])
            output.append(dict(stage=stage, scope=scope, records=len(samples),
                               **totals, observed=observed))
        limit = ledger.get("limits", {}).get(str(stage))
        comparable = limit is not None and observed is not None
        budgets[str(stage)] = dict(observed=observed, limit=limit,
                                   overage=max(0, observed-limit) if comparable else None,
                                   within_limit=observed <= limit if comparable else None,
                                   title_coverage="not_separately_reported" if stage == 1 else "counted")
    return output, budgets
