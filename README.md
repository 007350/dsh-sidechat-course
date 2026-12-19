# DeepSeek Harness 旁聊的主会话检索与用户消息增量同步

主会话把数据库从 PostgreSQL 改成了 MySQL，为什么同一工作区里的旁聊还会回答 PostgreSQL？[上游 0.5.2](https://github.com/heartmove/dsh-side-chat/tree/dd9dbb481cce16128a9e39966ae5e744e422160d) 提供独立旁聊和查阅开关，[Issue #3](https://github.com/heartmove/dsh-side-chat/issues/3) 指出它缺少读取主会话的工具。补上工具后，模型仍可能沿用旧答案。我们又验证了如何在用户单独授权后随问题附上新增决定。

这里是课程源码仓库。可审阅的插件改动在 [正式补丁](plugin/parent-context.patch)，四策略对照在 [实验补丁](plugin/experiment.patch)。两者从相同上游版本分别还原。[贡献说明](docs/contribution.md) 区分上游已有能力、插件改动、课程分析和智能体辅助。正式插件分支目前仅在本地，尚未发起上游 PR。

## 两条命令复算真实记录

在仓库根目录用 PowerShell 和 Python 3.13.9 运行。只用标准库，无需网络、DSH 或密钥。

```powershell
python -m unittest discover -s tests -v
python -m analysis.reproduce --data experiments/data --out results
```

预期 14 项测试通过，读取 68 条正式观测并生成 [结果表](results/tables.md)。[预算记录](results/validation.json) 中第二阶段的 `within_limit` 应为 `false`，因为历史实验把 3 次标题请求计入后为 103/100。命令只做离线复算，保留这次超额记录。

[报告审阅稿](docs/report.md) · [数据来源与范围](experiments/README.md) · [复现和核对步骤](docs/reproduction.md) · [上游基线与源码还原](plugin/README.md) · [许可与归属](THIRD_PARTY_NOTICES.md)

## 从一个回答跟到表格

[不可变类 qwerty](analysis/models.py#L7) 表示一种策略的一次正式回答。[两阶段解析器](analysis/ingest.py#L116) 调用 [phase_one](analysis/ingest.py#L48) 和 [phase_two](analysis/ingest.py#L99) 构造实例。[metrics.py](analysis/metrics.py#L13) 汇总得分、查询、有效轮次与用量。[run](analysis/reproduce.py#L57) 输出 [E8 数据](results/e8.csv) 和 [零起点图](results/e8.svg)。[回归测试](tests/test_analysis.py) 同时覆盖历史数据和单列的合成反例。

E8 中，A 沿用旧决定。C 先查近期记录，再搜索两次，总计 47,226 Token。D 随问题带入两条用户消息，在一次模型请求中答对，用量为 13,982 Token。这是历史实验的单题结果。正式代码的自动化回归和隔离界面验证另见贡献说明。
