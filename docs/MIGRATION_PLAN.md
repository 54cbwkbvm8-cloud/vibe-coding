# 奶蛙的荣光迁移方案

## 发布基线与完成口径

基线为 `feat/naiwa-fusion` 的 `5e0aea0`，本地标签 `baseline/modern-stack-m0`。迁移分支为 `feat/modern-stack-migration`。原项目运行入口 `app/main.py`、桌宠源码 `pet-src/源码/`、原 Windows 打包和可选官网组件继续保存。回退通过启动原发布包或切回原工作树实现，无需重写 Git 历史。迁移版和旧版的测试目录、发布目录及配置目录分开。

每阶段提交一批可验证的功能和对应说明，正式功能须通过相关回归。测试证据区分源码单元、模拟、完整进程、桌面、物理设备。未完成的本机项目标注 WIP。用户明确指定阶段后才执行该阶段。M0 原型止于界面、进程协议样件和兼容性验证。

## 现有功能、待办及代码去向

| 范围 | 基线能力与缺口 | 迁移处理 |
| --- | --- | --- |
| AI 与会话 | 搜题、助手、流式、停止、新建和分会话、Markdown/代码/公式、人设有实现与测试。4 个方向分别验证普通问答、搜题、快速问答和识屏。基线只允许官方 DeepSeek 地址；供应商能力表可扩展，任意自定义地址尚无批准的安全模式。真实付费 API 尚未复验。 | 保留 `deepseek_provider.py`、`chat_provider.py`、`provider_registry.py`、`conversation_store.py`、`chat_session.py` 和 `persona.py`，抽离 `MainWindow`/`AssistantController` 的调度与显示。M2 接线，M4 界面，M8 人设和状态。可配置地址先定义提供商校验策略。 |
| 截图与识屏 | 区域选择、预览、截图问答、一键识屏、同意与取消已有。隐藏桌宠并等回执，异常回退有合成证据。Windows 系统 200% 测过，混合 DPI、多屏、受保护画面和实际屏幕像素尚有覆盖缺口。 | M5 重写 `QWidget` 遮罩、窗口与 DPI 适配；M6 保留图像大小、格式、预算与请求语义，给 `image_payload.py` 移除 Qt 像素类型依赖。合成图测试与真人桌面授权测试分开。 |
| 本地语音与模型 | 麦克风选择、按需录音、声态、静音/停止、转写送入编辑器、下载/取消/重试/手动导入与 SHA 校验已有。真实麦克风、噪声和模型端到端待补。 | 保留 `voice_audio.py`、`voice_models.py`、语音许可版本。M6 换掉 `VoiceController` 的 Qt 线程和信号装配，继续 sherpa-onnx、SenseVoice、ONNX Runtime。 |
| 桌宠 | 原素材、动作表情、鼠标拖动、音效、饥饿、大小/位置/显隐、独立工作、快答气泡和状态同步可回归。回收站操作独立。旧自启项的真实系统迁移、错误状态的对照视觉、多屏和混合缩放仍须回归。 | M7 单独迁移 WinForms。替换 `System.Web.Script.Serialization` 素材 JSON 解码和旧 Framework 定位引用；维持原图层、手势、WMP COM 音效、Win32、文件投递、窗口和 named pipe ACL 测试。M8 接会话和状态，先双运行轨道对比。 |
| 文件与附件 | 图片、文档、文本、代码和受支持压缩包；选择/拖放/粘贴、预览、删除、状态、隔离、大小/数量、上下文预算和费用提示已有。会话中清除内容与只读保护需回归。 | 保留 `file_attachments.py`、`attachment_session.py`、`attachment_worker*`、`deepseek_pricing.py` 和文件测试，M4 换控件。基线 10 秒、内存双路径及稳定错误码均保留。截图与附件全链路用合成文件。 |
| Windows 桌面 | 置顶、不抢焦点、拖动/四边四角缩放、窗口位置、紧凑、托盘、透明度、热键检测/回滚、单实例和异常恢复已有实现。Windows 10、物理 AMD64、高刷、真实 100%/125%/150% 和混合 DPI 需补验。 | M5 将 `win32/` 和 Qt HWND/焦点处理替换成 Rust/Win32。先非侵入实现置顶与展示，再测用户主动输入、非客户区、托盘和回退。 |
| 设置与个性化 | JSON 迁移、安全 DPAPI、日志、软件头像、用户头像、背景、动画控制和主题已有。基线测试目录隔离曾出现过默认目录风险，后续自检入口已修复。 | M3/M4 共享令牌与 UI；M2/M9 将配置、DPAPI、撤销和日志边界固定到 Rust/Python；实际迁移回滚在专用 profile 验证。 |
| 可选官网 | 组件独立、手动浏览和登录、缺失回退、导入与校验已有。旧官网自动化退役，真人登录未验。 | M9 继续现有独立计划，保留 `official_web_component.py`、现有边界和测试。Tauri 壳自身不打开远程站点。 |
| 发布、质量和资源 | P7 AMD64 主程序、桌宠和附件进程，Windows 实例级测试已通过。旧长期运行、干净系统、真实登录/自启、签名和物理设备仍属验收缺口。 | 并行保留 PyInstaller、独立安全组件与构建产物作为退路。M10/M11 增加 Tauri Bundler、签名和同条件的规格化性能对比。 |

### 解耦风险和复用判断

本次静态扫描发现 Python 主包 128 个模块中有 71 个直接导入 PySide6，`services/` 下 42 个中有 11 个直接导入。重点是 `provider_worker`、`image_payload`、`window_geometry`、`screenshot_geometry`、`personalization_assets`、`official_web_process`、`browser_clipboard`、模拟工作线程和 Qt 桥接监听/截图/流发布。优先保持协议、数据结构、业务纯逻辑测试，逐个注入线程/窗口、字节图片、流输出和时间适配器。Qt 试验版本不得与 Tauri 主界面同驻。

C# 需逐项验证 `System.Web.Extensions`、.NET Framework 路径的压缩程序集引用、管道 ACL、DPI/分层透明窗口、GDI/PInvoke、`WMPlayer.OCX` 及回收站。素材及 WinForms 交互移植先过基线渲染、声效和拖动测试，再接新版壳。

DeepSeek 官方文档仍列 `deepseek-flash` 支持图片（JPEG/PNG/GIF/WebP），模型名称与能力独立校验。官方另列 Files API 与文件服务，本项目继续以只读本地提取和摘要作为通用文件路径；远端上传若未来引入，需单独批准、确认格式/限额、费用、数据删除政策和用户同意。M0 使用合成数据，无付费调用。[图像理解](https://api-docs.deepseek.com/zh-cn/guides/vision/)、[模型与价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)。

## 阶段顺序与验收门槛

| 阶段 | 改动 | 阶段验收 |
| --- | --- | --- |
| M0 | 标签、现状核验、工具体检、隔离原型、Windows 兼容性探针、架构与计划 | [实际验收](baseline/migration/m0/REPORT.md) 逐项标注，缺失工具不冒认 Windows 成品 |
| M1 | 经授权配置 Rust ≥1.92 的固定版本、MSVC x64 与 Windows SDK、隔离 Node；在独立工程建立 Cargo.lock、capability、CSP、检查与日志入口 | 先复跑 M0 的窗口、交互、剪裁、DPI、topmost、非抢焦点、热键冲突、托盘。验证 AMD64 产物、有效桌面会话和清理。透明窗口制约时保持可回退的系统圆角不透明方案。 |
| M2 | Python 无界面 CLI、服务生命周期、帧 schema、请求 ID、超时和取消、Rust Windows 命名管道客户端/服务端适配 | Python 子进程与 C# `hello`/`ping` 兼容实测，错误身份拒绝、断线重连、退出、无内容日志和停止不重复付费 |
| M3 | 同一令牌源生成 CSS/TS，按需引入经过核验的 shadcn/ui 组件，Motion 与减少动画联动 | 三主题、四档 DPI、颜色对比、键盘焦点、鼠标状态和减少动画 |
| M4 | 聊天、流式与公式、会话、设置、附件和费用 | 合成接口端到端，键盘和输入法，滚动、取消、预算、配置导入无破坏 |
| M5 | Rust Win32 快捷键事务、窗口、托盘、单实例、截图框选 | 冲突跨进程、注册回滚、前台策略、DPI/多屏、截图隐藏和异常恢复 |
| M6 | 语音服务、模型管理、识屏 | 主动捕获、提示与取消、合成音频/图片、离线模型和校验，授权后真麦克风 |
| M7 | 独立 `.NET 10` WinForms 端口，保留旧桌宠二进制 | 校准动作、位置、音效、原交互、桥接、跨 DPI 和独立模式；用于验证的旧版保持运行 |
| M8 | 桌宠快答/人设/状态/动画/主窗口同步 | 快答、停止、断线、内存消息同步与主题状态，单托盘和降级 |
| M9 | 原遗留功能、官网独立组件、正式配置迁移 | 对照上表逐项关闭或记录可验证缺口，覆测旧包导入、升级和回滚 |
| M10 | 性能、稳定性、安全审计 | 同 VM/同版本资源/同功能，至少 3 次启动与固定时长空闲；对比整个进程树、CPU/工作集/GPU/句柄与帧，报告负载差异 |
| M11 | Windows AMD64 Tauri Bundler、依赖与签名、交付 | 洁净系统、中文路径、版本图标、卸载、架构、可选组件缺失、校验和/隐私、真机覆盖表 |

## 前置条件与回滚

- 当前 Windows 缺 Rust/Cargo、MSVC C++ x64 组件及 Windows SDK。建议在下一条授权中一起批准这些开发工具，再由代理在隔离目录配置 Node 并处理验证。已有 ARM64 WebView2，先以现有运行时测 x64 壳和 PE，再据实决定是否追加。目标锁文件在实际 Cargo 可运行后生成。参考 [Tauri 前置条件](https://v2.tauri.app/start/prerequisites/) 与 [Arm64 主机的 x64 MSVC](https://learn.microsoft.com/en-us/visualstudio/install/visual-studio-on-arm-devices?view=visualstudio)。
- 失败可以独立回滚桌宠、主程序或可选组件，先锁定配置目录和 IPC 对应版本。在完成互操作验收前并行保留旧版发布产物，两套 UI 不在同一配置或同一用户进程测试中同时运行。用户配置迁移需备份并验证回滚；限制和测不到的环境明确记录。
