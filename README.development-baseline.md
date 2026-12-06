# 奶蛙的荣光 × 奶蛙桌宠：融合工作树

本仓库是「搜题软件 + 桌宠」融合项目的唯一开发工作树。两个上游仓库只作为只读基线，不在本仓库中改写历史。

## 目录

| 路径 | 内容 |
| --- | --- |
| `app/` | 项目 A「奶蛙的荣光」v1.0.0 源码（Python 3.11 + PySide6） |
| `pet-src/` | 项目 B「奶蛙桌宠」v2.5.1 源码（C# / .NET Framework 4.0） |
| `desktop/naiwa/` | Tauri/React 客户端、M2 Python 业务接线和 M3 设计系统 |
| `tools/` | 构建、素材、虚拟机脚本 |
| `docs/` | 设计、基线报告、验收记录 |
| `vendor/` | 发布包与体积较大的素材（**不进入 git**） |

## 工具链

| 工具 | 版本 | 说明 |
| --- | --- | --- |
| Git | 2.56.1（PortableGit） | 便携版，装在用户目录，不改系统 PATH |
| .NET SDK | **10.0.404** | 桌宠工程 `LangVersion 14.0` 需要 C# 14 编译器 |
| .NET SDK | 8.0.428 | 仅用于复现原始环境，不作为默认编译 |
| Python | 3.11.9 x64 | 主程序运行时 |
| 运行时依赖 | `app/requirements.lock` + `requirements-hashes.txt` | 安装时使用 `--require-hashes` |

安装依赖：

```powershell
python -m pip install --require-hashes -r requirements-hashes.txt
```

## 基线

- 项目 A：commit `1a84312`，77 个 Python 文件、19,038 行、277 项自动测试
- 项目 B：commit `55e005b`（= `origin/main`），19 个 C# 文件、5,738 行、81 条 `--self-test` 断言
- 桌宠素材：Release `v2.5.1` 的 `naiwa-pet-v2.5.1-portable.zip`
  - SHA-256 `4529f445e6b75f3f39a50c338ef54e6bbddb620db9772ca025fd88597e10b13b`

## 阶段

P0 基线 → P1 桥接骨架 → P2a 手势/事件/状态/令牌 → P2b 气泡与截图隐藏 → P3 设计规范 → P4 界面重做 → P5 人设与对话 → P6 整合 → P7 打包验收

| 阶段 | 状态 |
| --- | --- |
| P0 基线 | 完成 |
| P1 桥接 | 完成 |
| P2a | 桥接、手势和状态已有实现及自动验收 |
| P2b | 气泡、截图协同已有实现，分层窗口的屏幕像素待补验 |
| P3 | 设计系统已有实现和基线证据 |
| P4 | 界面、托盘、弹窗和动效已验收 |
| P5–P7 | 人设、快速对话、双进程及 Windows x64 旧包已验收 |

最新交接、阶段状态及测试证据见 [项目进度](docs/PROGRESS.md)。

现代化迁移在 `feat/modern-stack-migration` 开展。旧版回退点为本地标签 `baseline/modern-stack-m0`。见 [M0 验收](docs/baseline/migration/m0/REPORT.md)、[M1 验收](docs/baseline/migration/m1/REPORT.md)、[新工程运行说明](desktop/naiwa/README.md) 和 [迁移计划](docs/MIGRATION_PLAN.md)。

P2a 的令牌经标准输入传入：桌宠以 `--bridge --bridge-token-stdin` 启动，Python 写入一行 64 位十六进制令牌。WinExe 的标准输入重定向已在虚拟机验证（`--token-probe` 输出 `OK 13`）。

## Windows 基线命令

```powershell
# Python 自动测试
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# C# 构建
dotnet build pet-src\源码\奶蛙桌宠.csproj -c Release

# 桌宠自检
.\pet-src\奶蛙桌宠.exe --self-test .\docs\baseline\pet-self-test
```

## 约束

- 不修改两个上游仓库，不向任何 GitHub 仓库推送。
- 自动测试只使用假数据、本地模拟和临时目录。
- 日志只记录事件名与状态码，不记录问题、回答、图片、音频、转写文本或完整网址。
- `vendor/` 与 180 MB 素材永不进入 git；提交前用 `tools/check_large_files.sh` 检查。
## M2 现代版 AI 服务

新版 Tauri 的文本聊天走独立 Python AI 进程，和原版 PySide6 共用 DeepSeek Provider。配置和凭据沿用原版：有效的原设置只读继承，主动输入新 Key 时由 Python 通过 DPAPI 保存。[协议与限制](docs/AI_SERVICE_PROTOCOL.md) · [迁移进度](docs/PROGRESS.md)


## 新版客户端

在 `desktop/naiwa` 安装锁定依赖后运行开发服务器可查看本地合成界面。正式 Windows x64 客户端使用现有 Rust 宿主和随包 Python/C# 服务。开发画廊、响应式和正式 Provider 的验证入口见 [M3 验收](docs/baseline/migration/m3/REPORT.md)，组件和主题见 [设计系统](docs/DESIGN_SYSTEM.md)。

## M4 现代版会话与文件

新版的历史保存默认关闭。可在隐私设置显式启用本机 SQLite 历史，在 AI 模型设置连接官方 DeepSeek，可添加受支持的本地文件并在确认后发送提取内容。详见 [数据规则](docs/CHAT_DATA.md) 与 [M4 验收](docs/baseline/migration/m4/REPORT.md)。

M4.1 关闭会话保存时会保留之前保存的历史。可以在「隐私与安全」单独清除本机历史。图片附件当前发送文件名、格式和大小。见 [M4.1 验收](docs/baseline/migration/m4.1/REPORT.md)。
