# 从同一上游基线复原两种源码

[上游固定提交](https://github.com/heartmove/dsh-side-chat/commit/dd9dbb481cce16128a9e39966ae5e744e422160d) 的完整编号也在 `upstream-base.txt`。补丁包含新增源文件、测试、文档及必要上下文。两个版本**各应用一次，分别使用干净副本**。

|文件|本地来源提交|还原后的 Git tree|
|---|---|---|
|parent-context.patch|f90d37f4bb0be49b22a29b0e29aff691648f036c|2a1af9bdef2c092174d624f8e2d6ce198e5846b8|
|experiment.patch|3895efd0e24cc8f9a85e5e6be556d4a91e670ce2|c929de67c23200eaea0ce0fe5939d453d9688889|

第一份用于评审正式功能，第二份用于检查 A/B/C/D 的实现。两个来源提交均为本地标识，无需远端存在这些分支。实验记录的脚本指向实验工作树，未归档运行时构建的哈希，故只能核对代码对应关系。版本号维持上游设定。

在课程仓库根目录运行 PowerShell。需要 Git 和固定上游提交。以下示例为两个独立副本分别获取公开上游，已有副本可将 `$source` 改为该副本目录以便离线操作。先确认输出目录没有现成文件。

```powershell
$source = 'https://github.com/heartmove/dsh-side-chat.git'
$base = (Get-Content -Raw -LiteralPath plugin/upstream-base.txt).Trim()
foreach ($name in 'parent-context','experiment') {
    $dest = "../replay-$name"
    if (Test-Path -LiteralPath $dest) { throw "已有目录 $dest" }
    $patch = (Resolve-Path "plugin/$name.patch").Path
    git init -q -- $dest
    git -C $dest fetch --no-tags $source $base
    if ($LASTEXITCODE) { throw '找不到固定基线' }
    git -C $dest -c core.autocrlf=false checkout --detach $base
    if ($LASTEXITCODE) { throw '检出失败' }
    git -C $dest -c core.autocrlf=false apply --check $patch
    if ($LASTEXITCODE) { throw '补丁与基线不符' }
    git -C $dest -c core.autocrlf=false apply --index $patch
    if ($LASTEXITCODE) { throw '应用失败' }
    git -C $dest write-tree
}
```

将两行树号与上表逐字比对。正式版在 `../replay-parent-context` 下运行 `pnpm check:age`、`pnpm typecheck`、`pnpm test`、`pnpm build`、`pnpm check:dsh`。依赖下载需要网络或完整缓存。构建会重建副本的 lib 目录。冻结模块检查需本机 DSH Web Shell，否则脚本可能跳过。纯统计复现无需下载上游，见 [离线说明](../docs/reproduction.md)。

查阅工具、提取与预算在 `src/parent-context/`。权限和投递在 `src/index.ts`，面板在 `src/client/index.tsx`。查看 `scripts/parent-context-host.test.ts` 中的 lost enable response 与 retrying 测试可以定位本轮修复。上游入口见 [Issue #3](https://github.com/heartmove/dsh-side-chat/issues/3)。
