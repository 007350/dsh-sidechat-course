# 离线复核指南

## 一分钟核对主要结论

从含 `analysis` 和 `experiments` 的仓库根目录启动 PowerShell。已用 Windows 和 Python 3.13.9 验证。使用标准库，不需要安装包、连接模型、配置密钥或访问原工作目录。命令会重建 `results` 中的同名文件。若要保留自己的改动，将输出目录换成新目录。

```powershell
python -m unittest discover -s tests -v
python -m analysis.reproduce --data experiments/data --out results
```

第一条运行 14 项测试。第二条从 [第一阶段](../experiments/data/phase1.json)、[第二阶段](../experiments/data/phase2.json) 和 [其他请求](../experiments/data/ledger.json) 生成 8 份 CSV、1 张 SVG、1 份 Markdown 表和 1 份 JSON。只读统计字段，保留原评分。独立的 [合成反例](../tests/fixtures/synthetic.json) 只用于测试。原始回答和工作区文件不随仓库分发，无法据此重新人工判分。

|打开文件|核对位置|预期|
|---|---|---|
|[统一观测](../results/observations.csv) 与 [分组统计](../results/strategy_summary.csv)|按阶段和策略查看|40 + 28 条正式回答。第一阶段各组 10 题，其中 8 道事实题、18 个可评分字段|
|[分实验表](../results/by_experiment.csv)|第一阶段 E1|B 查询 3 次，C 为 0。E4 不进入判分分母|
|[E8](../results/e8.csv) 与 [图](../results/e8.svg)|按 A、B、C、D 顺序|13,316、46,199、47,226、13,982 Token。只有 A 错。两次搜索在同一步，记录时段未重叠|
|[E9 有效轮](../results/e9_validity.csv) 与 [汇总](../results/e9_summary.csv)|比较 all 和 strict|4 轮中仅恢复轮满足严格条件。B/C 全轮均查询 5 次，有效轮各 2 次|
|[E10](../results/e10.csv)|E10-Q1|A 和 D 都答对。A 使用旧记忆，D 查了工作区。二者均未调用父查询|
|[总账](../results/cost_ledger.csv) 与 [预算](../results/validation.json)|两行 total|阶段一 83 次，标题未单列。阶段二为 100 次助手请求加 3 次标题请求，超出上限 3 次|

`analysis_completed=true` 表示完成统计。`budgets["2"].within_limit=false` 记录历史违规。复算成功时仍应得到这个值。空值表示未记录、不适用或样本不足，不能直接按零处理。详见 [数据口径](../experiments/README.md)。

## 沿代码复核 E8 的 D 组

1. [load](../analysis/ingest.py#L116) 逐条调用 [phase_one](../analysis/ingest.py#L48) 或 [phase_two](../analysis/ingest.py#L99)。按阶段、实验、题、轮次、策略、尝试号去重。相同记录重复导出只算一次，有冲突时报告位置。
2. [qwerty](../analysis/models.py#L7) 是不可变数据类。只看 E8-Q1-D 时，2 条同步消息、0 次父查询、1 次模型请求对应 1 次回答。其 Token 分项为 2,434 + 11,264 + 0 + 284 = 13,982。
3. [summary](../analysis/metrics.py#L13) 接收实例，[strategies](../analysis/metrics.py#L32) 按阶段和策略汇总。[dynamics](../analysis/metrics.py#L39) 检查 E9，[costs](../analysis/metrics.py#L73) 将其他开销单列。[run](../analysis/reproduce.py#L57) 使用同一批实例输出 [表格](../results/tables.md)、CSV 和图。图从零开始并标明答案正误。
4. 在 [单元与回归测试](../tests/test_analysis.py) 查看 `test_end_to_end_and_counterfactual`。只改变合成样例的评分，正确数改变而 Token 不变。`ArchiveTests` 则直接使用两阶段数据。

## 检查两次输出是否一致

运行上面的两条命令后，在未放入其他文件的 `results` 目录上做下列检查。对照内容哈希，不比较文件时间。

```powershell
$first = Get-ChildItem -File results | Sort-Object Name | Get-FileHash -Algorithm SHA256
python -m analysis.reproduce --data experiments/data --out results
$second = Get-ChildItem -File results | Sort-Object Name | Get-FileHash -Algorithm SHA256
Compare-Object $first $second -Property Path,Hash
```

两次应各有 11 个文件，最后一条命令不应显示差异。打印稿中的 [架构图](figures/architecture.png)、[同步流程图](figures/sync.png) 和 [E8 印刷图](figures/e8.png) 已作为静态图片提供。印刷图以 E8 CSV 为依据，用 Pillow 13.0.0 排版。两条离线命令直接生成矢量图和数值表，不会重绘印刷版 PNG 或导出 Word。

## 插件代码与运行范围

若只核对论文数值，上述步骤已经足够。要查插件实现，请在独立目录按 [还原说明](../plugin/README.md) 从固定上游分别应用两个补丁，核对 Git 树号。插件构建依赖 Node、pnpm 及上游依赖，冻结模块检查还需要 DSH Web Shell。隔离界面和原模型实验的范围见 [贡献说明](contribution.md)。使用真实模型重跑可能产生费用，不属于离线步骤。
