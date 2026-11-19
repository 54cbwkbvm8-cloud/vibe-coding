# 桥接自检断言比对：P2a → P2b

日期：2026-11-19。问题：P2b 后桥接自检从「76」降到「72」，是否有断言被误删。

## 方法

- 用 `git worktree` 检出 `0259137`（P2a），用 .NET SDK 10 重新构建，
  运行 `奶蛙桌宠.exe --bridge-self-test`；
- 当前工作树（P2b）同样构建运行；
- 两侧各连续运行 10 次，`tools/vm/run_bridge_n.ps1` 记录退出码、PASS/FAIL 数与 `RESULT`。

## 结果

| 版本 | 断言数 | 10 次运行 | 证据 |
| --- | --- | --- | --- |
| P2a `0259137` | **79** | 10/10 PASS | `docs/baseline/p2b/bridge-p2a/`、`bridge-stability/p2a/` |
| P2b 当前 | **81** | 10/10 PASS | `docs/baseline/p2b/final2/`、`bridge-stability/current/` |

逐条名称比对（多重集合）：

- 只在 P2a 出现：**0 条**；
- 只在 P2b 出现：**2 条**
  - `bubble strips control and bidi characters`
  - `bubble marks truncated content`

即 P2b 没有删除任何断言，只新增了两条气泡清洗断言。

## 关于历史上的 72 条输出

`docs/baseline/p2a/bridge-self-test/bridge-self-test.txt` 只有 72 条 PASS，
末尾是：

```text
System.Exception: FAIL: empty frame gets error code
   在 NaiwaDesktop.BridgeSelfTest.Check(...)
   在 NaiwaDesktop.BridgeSelfTest.TestPipe()
...
RESULT: FAIL
```

该文件包含两条 P2b 才有的气泡断言，说明它是 **P2b 代码**运行的输出，
在管道帧用例 `empty frame gets error code` 处抛异常中止，其后的 9 条没有执行
（`valid sample bubble_append`、`valid sample capture_hide`、`valid sample capture_restore`、
`duplicate id rejected`、`rate limit rejects a flooding client`、
`second server on same name is rejected`、`bridge log contains no frame content`、
`bridge log records event names` 等）。

因此 72 不是「断言被删」，而是自检提前中止。

仓库中没有找到 76 条的日志；P2a 提交实测为 79 条。76 可能来自会话记录中的口头统计，
无法从现有证据复现。

## 稳定性

P2a 与当前版本各连续 10 次全部 PASS，`empty frame gets error code` 的异常未再现。
若后续再现，应按 `bridge-self-test.txt` 的堆栈排查管道帧错误路径，而不是跳过该用例。

## 结论

- 不需要恢复任何断言；
- P2b 新增 2 条气泡断言属于协议新增能力，写入 `DECISIONS.md` 第 61 条。