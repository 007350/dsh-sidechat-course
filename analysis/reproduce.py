"""python -m analysis.reproduce --data experiments/data --out results"""
import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
from html import escape

from .ingest import load, read_rows
from .metrics import costs, dynamics, strategies, summary


def write_table(path, rows, columns=None):
    keys = columns or list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def markdown(title, rows, columns):
    if not rows:
        return f"## {title}\n\n无对应观测。\n"
    def line(values):
        return "|" + "|".join("—" if x is None else str(x) for x in values) + "|"
    return "\n".join([f"## {title}\n", line(columns.values()), line(["---"]*len(columns)),
                     *(line(row.get(k) for k in columns) for row in rows)]) + "\n"


def svg(answers):
    """A zero-origin, monochrome figure generated from the same typed E8 rows."""
    width, height = 920, 115 + 66 * len(answers)
    high = max((x["tokens"] or 0 for x in answers), default=0)
    ceiling = max(10000, (high + 9999)//10000 * 10000)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" font-family="Microsoft YaHei, sans-serif">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="24" y="30" font-size="20">E8　每组单题总 Token 与答案判定</text>']
    for i in range(6):
        x = 80 + 126*i
        parts.append(f'<path d="M{x} 50 V{height-44}" stroke="#cccccc"/>')
        parts.append(f'<text x="{x}" y="{height-16}" text-anchor="middle">{ceiling*i//5:,}</text>')
    for i, row in enumerate(answers):
        y = 68 + i*66
        correct = row["correct"]
        label = {True: "正确", False: "错误", None: "未判定"}[correct]
        n = row["tokens"]
        fill = "#354858" if correct else "#eeeeee"
        num = f"{n:,}" if n is not None else "缺失"
        parts.extend([f'<text x="30" y="{y+23}" font-size="19">{escape(row["strategy"])}</text>',
                      f'<rect x="80" y="{y}" width="{(n or 0)*630/ceiling:.2f}" height="34" '
                      f'fill="{fill}" stroke="#222"/>',
                      f'<text x="738" y="{y+23}" font-size="18">{num}　{label}</text>'])
    return "\n".join(parts+["</svg>",""])


def run(data: Path, out: Path):
    obs = load(data)
    ledger = read_rows(data / "ledger.json") if (data / "ledger.json").exists() else {}
    groups = strategies(obs)
    rounds, dynamic = dynamics(obs)
    expenses, budgets = costs(obs, ledger)
    answers = [dict(**asdict(x), queries=x.queries) for x in obs]
    e8 = [x for x in answers if x["experiment"] == "E8"]
    e10 = [x for x in answers if x["experiment"] == "E10"]
    details = []
    for exp in sorted({x.experiment for x in obs}, key=lambda v: int(v[1:])):
        rows = [x for x in obs if x.experiment == exp]
        for g in strategies(rows):
            details.append(dict(experiment=exp, **g))
    out.mkdir(parents=True, exist_ok=True)
    for stem, rows in (("strategy_summary", groups), ("by_experiment", details),
                       ("observations", answers), ("e9_validity", rounds),
                       ("e9_summary", dynamic), ("cost_ledger", expenses)):
        write_table(out / (stem+".csv"), rows)
    write_table(out/"e8.csv", e8, "strategy correct supported recent search detail queries synced "
                "search_same_step search_overlap requests uncached cached written output tokens latency_ms".split())
    write_table(out/"e10.csv", e10, "question strategy correct supported source queries requests tokens".split())
    result = dict(analysis_completed=True, observations=len(obs), budgets=budgets,
                  e9_rounds=len(rounds), e9_strict=sum(r["strict"] is True for r in rounds))
    (out/"validation.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    (out/"e8.svg").write_text(svg(e8), encoding="utf-8", newline="\n")
    s = {"strategy":"组", "scored":"已判分题", "correct":"完全正确", "correct_fields":"对的字段",
         "total_fields":"可核字段", "queries":"父查询", "requests":"助手请求", "tokens":"Token"}
    e = {"strategy":"组","correct":"正确","queries":"父查询","requests":"助手请求","tokens":"Token"}
    body = ["# 可复算表格\n\n空值表示该项未记录或没有适用观测。预算单独见 validation.json。\n",
            markdown("第一阶段", [r for r in groups if r["stage"]==1], s),
            markdown("E8", e8, e),
            markdown("E9", dynamic, {"scope":"范围","strategy":"组","observations":"轮数",
                                     "hints":"提醒","queries":"父查询","tokens":"Token"}),
            markdown("E10", e10, {"question":"题目",**e,"supported":"证据支持","source":"依据"}),
            markdown("两阶段总账", expenses, {"stage":"阶段","scope":"范围","requests":"助手请求",
                                            "titles":"标题请求","observed":"观察请求","tokens":"Token"})]
    (out/"tables.md").write_text("\n".join(body), encoding="utf-8", newline="\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("experiments/data"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.out), ensure_ascii=False))


if __name__ == "__main__":
    main()
