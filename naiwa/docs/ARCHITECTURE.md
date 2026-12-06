# 奶蛙的荣光现代化架构

## 目标与当前落点

M0 保留 `app/`、`pet-src/`、`protocol/` 和 1.0.0 发布链路。`prototypes/modern-m0/` 只承载合成界面、最小 Tauri 壳和独立测试。下图为后续目标。可运行范围与补验条件见 [M0 验收](baseline/migration/m0/REPORT.md)。

```mermaid
flowchart LR
  UI[React 前端<br/>TypeScript、Tailwind、shadcn/ui、Motion] -->|受控命令和有界事件| Shell[Tauri 2 与 Rust 桌面核心]
  Shell -->|Win32| Win[快捷键、窗口、托盘、截图、DPAPI]
  Shell -->|独立管道及请求取消| AI[Python 无界面 AI 服务]
  Shell <-->|现有命名管道 v1| Pet[C# .NET 10 WinForms 桌宠]
  AI -->|模型适配器| API[DeepSeek API / 批准的供应商]
  AI -->|按需加载| Voice[sherpa-onnx / SenseVoice / ONNX Runtime]
  AI -->|子进程隔离| Attach[附件解析器]
  Shell -->|本地批准后启动| Site[可选官网浏览器独立进程]
  Shell --> Config[版本化 JSON / 凭证引用]
```

## M1 实现边界

`desktop/naiwa/` 以局部 React 状态维持当前对话和请求序号，经 Tauri 主窗口自己的权限清单调用命令；Rust 驱动 Windows 窗体和通知区。旧版 Python/PySide6、官网组件及 WinForms 源码延用现有入口。

- 合成 Python 夹具使用 Rust 创建的继承标准输入输出。一请求一子进程，最多四并发；8 KiB 帧、2,000 字节输入、严格版本与分片序号。超时和取消由 Rust 结束本次进程。渲染器同时按请求号拒绝过期数据。
- C# 桌宠继续使用已经批准的 v1 命名管道。Rust 只启动同一安装目录下的合成会话实例。通过同一 PID、SID、继承 stdin 中的一次性随机令牌和 `trusted` 回执后，才开放固定显隐与合成气泡动作。
- 持久 Python 服务仍是 M2 的比较项。继承标准输入输出便于单父进程持有和回收，命名管道适用于多重独立连接、保留常驻模型时的恢复或隔离，并要求另外验证 ACL、端点身份和握手。现有桌宠保留原管道。

## M1.1 生命周期与观测

Rust 的退出门闩先封锁新请求，再取消已登记的 Python 请求、请求桌宠顺序关闭，最后销毁本应用 WebView 并退出。固定的 Python/C# 子组件由各自的匿名 Job 持有，Windows 关闭宿主留下的最后句柄时处理已分配的子进程。Windows 背景的共享 WebView2 进程既不进 Job，也不依进程名终止。产物和 Windows 验收的所有权范围、预分配窗口及观测限制详见 [进程生命周期](baseline/migration/m1.1/LIFECYCLE.md)。

## M1.2 验收架构

Windows 来宾运行器在本机用户会话启动固定审核场景，保存运行 ID、实际 PID、创建 FILETIME、心跳、预检与终态。Mac 默认读取 Windows 异步同步的状态文件，避免在交互期间启动新的来宾控制命令。终态前同步结构化事件，默认在 Mac 直接收集，详细日志和截图留在 Windows。必要时可用同一 ID 重新核对来宾进程；旧 P7 与新版探针仍共享输入互斥。测试工具位于工程之外的独立运行目录，生产桌面应用不调用该运行器。详见[来宾验收](baseline/migration/m1.2/HARNESS.md)。

## 组件职责

| 组件 | 职责和数据边界 |
| --- | --- |
| React | 聊天、主题、窗口控件、设置、附件预览和操作反馈。以合并后的展示片段渲染流事件，Markdown 默认禁用原始 HTML。展示脱敏凭证状态和模型能力。 |
| Rust/Tauri | 窗口、托盘、Win32 消息、截图坐标与排除窗口、单实例、全局快捷键事务、子进程管理、访问控制。按窗口标签定义 capability，限制来源和 CSP。 |
| Python | 保留模型请求、响应迭代、多轮上下文、语音、解析、预算和本地模型校验。通过服务适配器替代 QThread、QImage 等表示。在迁移期间 Qt 发布版仍独立可运行。 |
| WinForms 桌宠 | 继续独立运行，保留桌宠素材、交互、声效、饥饿状态和独立菜单。融合模式沿用批准的单托盘和气泡交互，桥接失败回退。 |
| 可选官网浏览器 | 延续独立可见组件、手动登录、本地导入、版本与哈希校验。控制通道限生命周期和既有主题交互，页面内容、Cookie 与凭证不进入主系统。 |

## 生命周期和 IPC

- Rust 管理本次启动的 Python 和桌宠，记录进程句柄、路径和 PID。Python 可按需启动，模型首次明确使用时加载。常驻环境仅保留新壳与必要进程。启动、健康检查、重连、退出分别使用明确的截止时间和有界队列。
- 先验证命名管道端点 PID、当前用户 SID 与安装路径，之后才交付握手数据。获准的自有进程采用继承通道发送短时一次性凭证。管道限制本用户及本机，防止低信任连接扩大权限。Rust 对照 [桥接协议](BRIDGE_PROTOCOL.md) 的帧长、schema、限流、深度、拒绝码和共享样例实现。桌宠 v1 独立演进，Python 使用不同服务名和单独协议版本。
- Python 以 `request_id` 关联开始、分片、结束、错误和取消。单调序号去重、拒绝过期事件，取消只终止该请求。同版本握手失败时禁用相应功能并保留用户可见的降级提示。授权退出只结束自有子进程，异常退出时依次取消请求、请求正常关闭，再按截止时间清理自己的句柄和进程。禁止透明重发已可能送达的付费请求。
- M1 的受控匿名管道已实际连接冻结 Python，C# v1 端点的 PID、SID 和单次握手在原桌宠上已验证。整合测试使用合成帧。正式常驻 Python 的生命周期和传输适配属于 M2。

## 数据与权限

- 继续用 Windows DPAPI。React 可通过专用设置动作提交新凭证，读取仅返回配置状态。Rust 解密的凭证只经验证后的进程边界交付给需要它的 Python，不进入通用诊断、渲染事件、命令行或环境变量。
- 文件由用户主动选择或拖入，后端只授予该次请求的不透明文件标识。附件继续只读、有限时和资源、ZIP/路径/敏感名检查与安全摘要。截图和音频主动触发、有状态和撤销，在内存过边界，按同意和权限组合发送。严格保留桌宠回收站的独立用户操作。用户内容、正文和敏感绝对路径均不落业务诊断。
- 迁移读已知版本的 JSON，映射经校验的字段，备份和原子写入新目录。基线仍可用原配置。运行 M0 到 M 阶段验收均使用不同配置根。现有 DPAPI 数据原地可读范围必须实测，不自动导出凭证。会话维持默认内存语义。仅在明确需要可持久查询的数据时引入 SQLite，另行确认保留和清除规则。
- 所有 renderer 入口采取最小权限。文件访问、支付网络请求、Shell 和凭证均经固定且窄的命令边界。外部模型和官网客户端由后端或可选进程管理，前端 CSP 不允许任意远程内容。依赖锁定、来源、许可证、审计及产物清单进入同一发布记录。

## Windows 与发布约束

原生 Rust 负责 `RegisterHotKey`、窗口扩展样式和 Win32 非客户区交互。静态的 Tauri 窗口配置仅是起点。前台输入与不抢焦点展示分别设计，按明确用户动作转移焦点。截图保持 `capture.hide` 回执与 DWM 同步先于取帧，失败放弃截图。坐标统一经过屏幕原点和 DPI 映射，分别覆盖 100%、125%、150%、200% 及混合 DPI。

正式包使用 Tauri Bundler，要求目标三元组 `x86_64-pc-windows-msvc`，并核查主进程、附件子进程、Python 与 C# 的 PE 机器码。Sidecar 资源按 Tauri 目标后缀打包。安装器和子组件版本在独立干净 Windows 实例验证，Parallels ARM64 内的 x64 模拟数据单独标注。[Tauri Sidecar](https://v2.tauri.app/develop/sidecar/)、[Windows 安装器](https://v2.tauri.app/distribute/windows-installer/)、[Tauri 权限](https://v2.tauri.app/security/capabilities/)、[Win32 扩展窗口样式](https://learn.microsoft.com/en-us/windows/win32/winmsg/extended-window-styles)

## M2 正式 AI 路径

原版 Qt 和新版 Python 入口共用 `ProviderExecution`、Provider 注册和配置解析。新版通过 [Python AI 服务协议 v2](AI_SERVICE_PROTOCOL.md) 继承 stdin/stdout。Rust 负责请求单飞、顺序核对、时间预算与 Job 回收。Python 从旧配置读取模式及模型，构造系统提示词、人设与 HTTP 请求。React 保留成功对话轮次并在新建对话时轮换会话标识。浏览器示例与原生入口各走独立路径。配置和测试对照见 [依赖与复用](baseline/migration/m2/DEPENDENCIES.md)。

## M3 渲染层

`pages/app.tsx` 保留 M2 状态机及安全 API 调用，`components/layout.tsx` 提供与窗口控制职责分开的视觉框架。React 更新标题栏图标前从现有窗口接口取得实际状态。窗口、命名管道及退出管理继续由原生宿主承担。

消息组件按消息对象记忆化，仅活动消息随流式分片更新。分片与终态按相同的 React 调度优先级处理，Rust 通道和 reducer 继续按标识和序号防止过期数据进入当前对话。在滚动区域附近才跟随内容，用户向上阅读时可以显式返回底部。无登录及本地凭据旁路。

`pages/settings.tsx` 通过设置行和分类显示实际外观及现有受控能力。组件验证和合成布局样例由构建模式隔离。正式版只使用随包素材和原有 Sidecar。

## M4 数据与设置

Rust 管理历史数据库、外观偏好及头像。Python 管理 AI 配置与 DPAPI 凭据。Rust 文件选择器和附件确认状态只向 WebView2 返回必要的显示数据。Python 正式服务复用旧版附件解析进程与 Provider；语音、截图和桌宠框架继续沿用阶段边界。见 [本机会话和配置](CHAT_DATA.md)。

M4.1 会话仓库区分暂停写入与显式清除。附件选择与确认受工作区代次约束。原生预检与受信任用户会话边界见 [M4.1 原生验收](baseline/migration/m4.1/NATIVE_ACCEPTANCE.md)。
