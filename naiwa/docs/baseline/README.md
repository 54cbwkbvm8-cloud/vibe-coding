# P0 基线报告

本目录保存融合前的三份基线结果，用于后续对比「是否退化」。

| 文件 | 内容 | 生成方式 |
| --- | --- | --- |
| `tool-versions.txt` | 虚拟机、git、.NET SDK、Python、venv 版本 | `tools/vm/report-versions.ps1` |
| `python-tests.log` | 277 项 Python 自动测试的完整输出 | `tools/vm/run-baseline.ps1` |
| `dotnet-build.log` | 桌宠 C# 构建输出 | 同上 |
| `pet-self-test.log` | `--self-test` 输出 | 同上 |
| `pet-self-test/` | 自检生成的 PNG、ICO 与日志 | 同上 |
| `p1/python-tests.log` | P1 全部 Python 测试（296 项） | `tools/vm/run-p1.ps1` |
| `p1/pet-self-test/` | P1 回归的桌宠自检（93 条） | 同上 |
| `p1/bridge-self-test/` | 桥接自检（47 条 + 5000 次模糊测试） | 同上 |
| `p1/security-tests.txt` | 跨用户、网络登录、抢注结果 | 手动执行并记录 |
| `p2a/python-tests.log` | P2a 全部 Python 测试（299 项） | `tools/vm/run-p2a.ps1` |
| `p2a/pet-self-test/` | 手势改造后的原版自检（93 条） | 同上 |
| `p2a/bridge-self-test/` | 令牌、设置兼容、帧、限流等（76 条） | 同上 |
| `p2a/visual/` | 纯色背景的前后对比图 | `tools/vm/visual-compare.ps1` |

## 复现

```powershell
# 1. 安装工具（仅首次）
powershell -ExecutionPolicy Bypass -File \\Mac\Home\Documents\naiwarongheban\merged\tools\vm\install-tools.ps1

# 2. 复制代码、解出素材、创建 venv
powershell -ExecutionPolicy Bypass -File \\Mac\Home\Documents\naiwarongheban\merged\tools\vm\prepare-work.ps1

# 3. 跑三份基线
powershell -ExecutionPolicy Bypass -File \\Mac\Home\Documents\naiwarongheban\merged\tools\vm\run-baseline.ps1
```

## 标注规则

- 「自动测试」= 使用模拟 API、合成图片、合成音频、假 Key。
- 「虚拟机人工测试」= 在 Parallels Windows 11 中由人操作键盘鼠标。
- 「物理真机」= 真实 Windows 硬件、双屏、混合缩放；本阶段未覆盖。