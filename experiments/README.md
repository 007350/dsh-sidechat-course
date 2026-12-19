# 数据范围与来源

原始实验于 2026-12-19 在 DSH 中使用 Step-5 / max 和合成项目 BlueWhale 完成。每组初始化强制 recent。第一阶段复用同一批旁聊，第二阶段每个实验重新建主会话和四个旁聊。本目录仅留计数、评分、枚举和相对时序，不分发工作区文件、模型请求、回答、回执、账号或会话标识。使用记录内已有的人工复核结果，不对原文重新判分。

- `phase1.json` 从第一阶段 experiment-results.json 的 57 条记录选出 40 条 kind=sidechat。phase 是实验名，id 去掉组别后是题号。fullyCorrect 为空的 E4 只计开销。E3-A 采用归档修订的 1/6，不能因否定句中出现 Redis 就判对。阶段一没有统一的证据标签，留空。
- `phase2.json` 取第二阶段 48 条中的 28 条正式题。questionId 保留恢复轮标记。lookupSequence 直接计模式，timing 仅保留 E8 同一题内相对首个工具调用的毫秒差与步骤。step 相同不代表执行重叠。E9 按运行状态、轮前增长标志、发送及轮后版本复判。sharedCacheHit 属于推断。E10 的 evidenceClass 是对历史来源标签的缩写，保留旧记忆、工作区、父会话、二者结合和上轮回执。
- `ledger.json` 单列第一阶段 18 条、第二阶段 20 条其他工作。第一阶段主初始化来自 experiment-state.json 的 mainInitial，与 mainInitializationCost 对照。第一阶段没有单列标题请求，表中留空。第二阶段逐条核对 assistant/message 和 session/title-llm-request。标题次数计入预算，未单列可拆的标题 Token。未按次数估补。
- 原 JSON 与 CSV 在相同正式题上按 id 比对请求、Token、评分等共同字段，只取一次。历史的工具轨迹用于辨别证据来源，不能用工具次数替代。`tests/fixtures/synthetic.json` 是独立反例，默认复算不读取它。

数据重算能核对算术、分组、排除规则与表格，不能证明当时的服务端状态、重新评价答案措辞或推断实际账单。上游版本见 [插件说明](../plugin/README.md)。
