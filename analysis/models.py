"""One answer may span several model requests and several tool calls."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class qwerty:
    """课程指定类名。一个阶段、实验、题目、轮次、策略及尝试下的一次正式回答。"""

    stage: int
    experiment: str
    question: str
    round_no: int
    strategy: str
    attempt: int = 1
    correct: bool | None = None
    supported: bool | None = None
    source: str | None = None
    correct_fields: int | None = None
    total_fields: int | None = None
    recent: int | None = None
    search: int | None = None
    detail: int | None = None
    requests: int | None = None
    uncached: int | None = None
    cached: int | None = None
    written: int | None = None
    output: int | None = None
    tokens: int | None = None
    latency_ms: float | None = None
    hint: bool | None = None
    synced: int | None = None
    omitted: int | None = None
    strict: bool | None = None
    exclusion: str | None = None
    running: bool | None = None
    before_growth: bool | None = None
    revision: int | None = None
    after: int | None = None
    order: str | None = None
    new_tools: int | None = None
    cache_hit_inferred: bool | None = None
    build_ms: float | None = None
    full_reads: int | None = None
    search_same_step: bool | None = None
    search_overlap: bool | None = None

    def __post_init__(self):
        if self.strategy not in ("A", "B", "C", "D"):
            raise ValueError(f"invalid strategy {self.strategy!r}")
        if self.stage not in (1, 2) or not self.question or not self.experiment:
            raise ValueError("missing or invalid identity")
        if self.round_no < 1 or self.attempt < 1:
            raise ValueError("round and attempt must start at 1")
        for name, value in vars(self).items():
            if type(value) in (int, float) and (value < 0 or not isfinite(value)):
                raise ValueError(f"invalid count or duration: {name}")
        if self.correct_fields is not None and self.total_fields is not None:
            if self.correct_fields > self.total_fields:
                raise ValueError("correct_fields exceeds total_fields")
        buckets = self.uncached, self.cached, self.written, self.output
        if self.tokens is not None and None not in buckets and sum(buckets) != self.tokens:
            raise ValueError("token buckets do not add up")
        if self.strict is False and not self.exclusion:
            raise ValueError("excluded round requires a reason")

    @property
    def key(self):
        return (self.stage, self.experiment, self.question, self.round_no,
                self.strategy, self.attempt)

    @property
    def queries(self):
        counts = self.recent, self.search, self.detail
        return None if None in counts else sum(counts)
