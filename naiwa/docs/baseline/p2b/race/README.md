# 悬浮球用例偶发失败：根因与修复证据

日期：2026-11-19。环境：Windows 11 ARM64 虚拟机，x64 Python 3.11.9（模拟运行），
Qt 通过 PySide6 渲染。所有命令都在虚拟机当前用户会话内执行。

## 症状

`test_returning_to_assistant_mode_resets_manual_visibility` 偶发失败：

```text
File "app\tests\test_assistant_ui.py", line 344
    self.assertFalse(assistant.ball.isVisible())
AssertionError: True is not false
```

失败点在 `set_ball_visible(False)` 之后、切换模式之前，与 mode 切换无关。

## 复现与定位

| 运行 | 结果 | 证据 |
| --- | --- | --- |
| `fecd083` 单用例 × 30 | 1 次失败（第 15 次） | `fecd083-fail-trace.txt`、`fecd083-fail-out.txt` |
| `0259137`（P2a）单用例 × 10 | 1 次失败（第 1 次） | `p2a-fail-01.txt` |
| `c8de41b`（P2b）单用例 × 10 | 1 次失败（第 3 次） | `p2b-fail-03.txt` |

两个提交都会红，说明不是某个提交引入的回归。

失败时的调用轨迹（`fecd083-fail-trace.txt`）显示：`set_visible_animated(False)`
已启动 160 ms 的淡出动画，但直到测试断言时 `_fade_finished` 从未触发。
通过的运行里同一条动画在约 203 ms 内完成。

独立最小探针（100 次 `QWidget.show()` 后启动 160 ms `windowOpacity` 动画，
`QTest.qWait(240)`）：

- 14/100 次动画仍在 Running；
- 动画 `currentTime()` 只有 36–151 ms，而墙钟等待已 235–250 ms；
- 偶发一次墙钟 703 ms、动画 0 ms（事件循环被整段阻塞）。

结论：在 ARM64 模拟环境下，Qt 动画时钟会落后墙钟最多约 3 倍，
`QTest.qWait(DEFAULT_FADE_MS + 80)` 这种**固定墙钟等待**无法保证动画完成。
同一类问题还导致 `test_input_and_bubble_scale_reasonably_with_large_ball`
偶发失败（170 ms 宽度动画，`qWait(220)` 后宽度仍为 264），见
`suite-before-fix-fail.txt`。

## 修复

测试不再猜动画时长，改为**条件轮询**：`AssistantUITests.wait_until(predicate)`
每次 `QTest.qWait(20)` 泵事件，最多 2 秒；超时仍失败，不放宽断言。

替换点：

- 淡出后等待 `not ball.isVisible()`（3 处）；
- 淡入后等待 `windowOpacity() >= 0.999`（Qt 的 opacity 按 1/255 量化，
  0.992 尚未到终点）；
- 输入条宽度动画等待 `bar.width() == 600`。

生产代码未改：真实运行中事件循环持续运转，动画会正常结束；缺陷只在测试的
固定时长假设里。

## 验证

| 验证 | 结果 | 证据 |
| --- | --- | --- |
| 单用例 × 30（修复后） | 30/30 通过 | `final-pass-01.txt` … `final-pass-30.txt` |
| 全套 300 项 × 3 | 3/3 通过 | `suite3-pass-01..03.txt` |
| 全套 300 项 × 3（复跑） | 3/3 通过 | `suite4-pass-01..03.txt` |
| `run_all_tests.ps1` | BUILD/ PYTHON 300 / SELFTEST 98 / BRIDGE 81 全绿 | `../final2/SUMMARY.txt` |