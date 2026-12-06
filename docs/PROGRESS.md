# 融合项目进度

更新：2026-12-06。接手以本节和 `docs/DECISIONS.md` 的最新决定为准，下面的日期和“下一步”均属于历史记录。

## M4.1 补充修复与原生验收 · WIP

- 用户授权 M4.1，M4 暂不封板。保留 `baseline/modern-stack-m3` 和原 M4 候选，当前仍为 `feat/modern-stack-migration`。
- 历史暂停和清除已分开。附件选择与授权随会话失效，补充解析重试和图片能力文案。已产生 0.2.4 AMD64 候选。提交 `7546196`、`152baf7`、`9707424`。
- Windows AMD64 Rust 非 GUI 批次 28 通过，1 项真实桌宠用例独立通过。Vitest 33 项、Chromium 9 组、运行器契约 15 项通过。中文路径校验 142 个载荷、116 个 AMD64 PE32+。随包冻结 Worker 使用隔离合成数据通过真实 DPAPI 安全检查。
- 早期原生预检发现该会话已有 M3。后续会话空闲时，0.2.4 在 Windows 200% 实际启动，可信桌宠、托盘退出和 12 个受管进程清理通过。继续执行 `m41-workspace`、十轮托盘和 30 分钟综合验收。完整证据见 [M4.1 报告](baseline/migration/m4.1/REPORT.md)。M5 尚未开始。
- 原版 Python 真实桌宠气泡 1 项和 AMD64 Rust 随包桌宠真实管道 1 项已补跑通过。生产包原生文件选取和本地解析专项通过。原生工作区长测运行 ID `bbb616a500d89a55215bafec914d36b9` 已度过预备步骤。预备步骤验证附件正文经过正式 Provider、原文件哈希保持一致，以及图片文件信息提示与敏感文件拒绝。首次计时完成 11 轮、227.245 秒，第 12 轮输入读回未确认，终态 UNVERIFIED。第 2 个托盘专项 `1d1dd152fceefedce40e285dcce23cd9` 已 10/10 通过，65 个身份全部退出。短专项 `138f750a5de1d557117efd031235eef0` 通过，原生恢复上次会话、深色设置及头像。验证删除消息消除后续 Provider 上下文，暂停保存和清除后 SQLite 无历史。原生 ZIP 已交付。第二次综合试次 `50640f5c85b11978806986512c7b49d4` 在计时前保留了默认模型，记为 UNVERIFIED。补上模型字段写入及保存后的核对，第三次 `3ddef90ed4caf63244971d0cf549871e` 未给空的密码框写入测试文本，仍未开始计时。组合长测已在入口调用实际冻结 Worker 初始化 DPAPI 所属测试目录。第四次 `2c6f8744c73aa0b8e338a7e1280dab5b` 计时 813.730 秒、45 轮，止于停止分支键盘输入读回。第五次 `9988122e92a2115ec6eff3b9e3eb6f30` 的目标窗口位于前景，但在第一轮显示设置页，未获计时通过。第六次 `98c093a0af3ba95c94d6a5edb4eebb9a` 在已单独通过的附件定位步骤中断。第七次 `68a3be8a5ddf18302dbb0ba46463431d` 未获得历史同意按钮的可访问性动作。第八次 `bf33317fee52b44be124aaaa550d43b4` 使用已验证的原生点击，接手先核对此 ID 的单次计时终态。提交 `c371ea2` 托盘专项改用同一 M4 冻结验收 Worker，短专项补充删除后实际请求上下文和暂停保存时清理 SQLite 的证据。

## M4 聊天、会话、设置与附件 · WIP

- 用户审核通过 M3 核心验收并有条件封板，授权进入 M4。实际分支 `feat/modern-stack-migration`。本地 `baseline/modern-stack-m3` 固定于 `35a22c0`，M3 测试 ZIP 已重新核验 SHA-256。其余基线与用户未跟踪脚本保留。
- M4-A 定向复查 AI 重启后的托盘恢复。已重新拆解 M3 长测句柄数据，末次比首次多 280 个，其中末次活跃 Python 工作进程和专用控制台占 264 个。WebView2 多 75 个、桌宠少 58 个、主进程少 1 个。30 个样本只覆盖该次条件，M4 用同口径补测，长期趋势保留 M10。证据见 M3 资源归因（本地证据）。
- 原 Qt 会话只存在于内存，旧 React 同样没有持久历史。M4 默认仍不保存历史，经明确启用后由受信任后端保存，测试只用独立目录和合成会话。阶段状态和验收入口见 [M4 记录](baseline/migration/m4/REPORT.md)。

- 托盘名称修复和通知图标核验提交 `e8b9b5f`。Windows 已构建独立 AMD64 专项本体。两次精准托盘调度由来宾预检报告同一已有实例，不触发模拟输入。原生完整交互尚待独立可用会话。
- Rust SQLite、React 聊天、设置、附件、头像已接线。工作代码提交为 `907143e`、`72c745f`、`0d578e7`、`f4577ab`、`91e30ae`、`2a88e1a`、`3810d26`。正式 API 仍为 DeepSeek 官方 HTTPS。历史默认关闭，附件处理与头像规则见 [数据管理](CHAT_DATA.md)。
- Mac Vitest 30 项、Chromium 9 组及来宾运行器 13 项通过。无 Qt 92 项通过、2 项 Windows 专项跳过。Windows 原版 Python 593 项中 590 通过、3 项桌宠夹具跳过，两项令牌测试独立补跑通过。Windows 附件 75 项、AMD64 Rust 27 项、C# 独立桥接自检 93 项通过，实际桌宠进程测试因已有实例未执行。Windows 独立冻结服务一批 100 正常、30 取消、20 预期失败、30 附件解析达到目标，合成负载共 217.750 秒。
- Windows x64 测试 ZIP 0.2.3 已在中文路径核对 142 个载荷、116 个 AMD64 PE32+，冻结 Worker 已用隔离配置验证。Mac 桌面测试 ZIP 与 SHA-256 已复核。M4 原生 GUI 预检发现现有宿主，未启动待测应用。原生托盘、业务、30 分钟连续操作及预览仍待空闲来宾会话。证据和恢复顺序见 [M4 验收](baseline/migration/m4/REPORT.md)。M4 维持 WIP。

## M3 React 设计系统与原生界面 · 有条件封板

- 用户审核 M2 本地验收并有条件封板，`baseline/modern-stack-m2` 指向 `2c3a7e7`。M2 包和两份原有未跟踪虚拟机脚本保留。真实付费 API、物理 x64、混合/低于 200% 的真实 DPI 和真实中文候选词继续延期。M2 的退出观测与默认日志隔离列入 M3 回归。
- M3 保留 M2 正式请求、会话和窗口入口。已完成公共组件、应用标题栏、收合侧栏、对话布局与 10 个设置分类。正式接线仍包含文字问答及停止、凭据状态和保存、外观、绑定过的窗口策略及桌宠基本动作。会话持久化、附件、截图、语音及个性化底层功能按 M4 等原阶段迁移。
- Chromium 已完成主题、设置导航、MathML、代码、表格、窄窗抽屉、合成输入法事件和 10/50/100/300 条消息验证。Windows 已产出独立 AMD64 验收版，真实 200% 初次探针完成首问和追问，后来一轮 Unicode 编辑未确认，归档试次后区分输入探针和产品行为。生产 AMD64 ZIP 已生成，在中文路径复验 86 个载荷和 62 个 AMD64 PE32+ 文件。原生矩阵及 30 分钟长测的终态已归档。
- 当前分支 `feat/modern-stack-migration`。Windows AMD64 Rust 16 项、无 Qt Python 19 项、Vitest 19 项、来宾运行器 12 项、Chromium 7 组交互通过。设置矩阵有 40 张浏览器截图。当前生产包启动、可信桌宠及托盘退出通过，单次生产烟测拥有的 14 个进程全部结束。预览已复核 19 项原生画面和动效及两张总览。
- 实体按键及指针生产矩阵 `717db0d3d9ebd179c47f113d18170fd7` 在真实 200% 完成 20/20 轮和 3/3 组固定种子操作，17 个已追踪进程全部结束。生产式不抢焦点专项通过，另有 9 个已追踪进程正常结束。WebView2 正式 Provider 回环试次 `52f87ff5ef0307b7b760d51819340387` 在同一 DPI 连续运行 1,833.96 秒，237 个请求，489 个已追踪进程全部结束。证据集中在 [M3 验收](baseline/migration/m3/REPORT.md)。独立异常恢复补验验证 Python 退出提示和下一次请求恢复。其后验收版托盘最小化恢复未确认，已保留完整原始试次。M4 等待用户另行确认。

## M2 Python AI 核心与正式接线 · 本地验收通过

- 用户审核通过 M1.2，确认 M1 有条件封板并开始 M2。本地回滚标签 `baseline/modern-stack-m1` 指向 `c9a16cc`。M1.2 [原始报告](baseline/migration/m1.2/REPORT.md) 继续保留延期事项及失败证据。
- M2 首批固定旧 Provider 的命令、SSE、停止及会话语义，再分离 Qt 适配器。目标协议使用继承 stdin/stdout，Rust 保留 Job 和应用退出门闩，测试 HTTP 注入只存在于独立测试入口。
- 阶段顺序为契约 → 共用执行核心 → 正式 Sidecar → Rust/React → Windows 回归与打包。跨用户 ACL、物理 x64、真实设备、真实付费 API、DPI 和 M1.2 已登记资源项继续延期。

- M2-A/B 已完成第一批契约及共用执行器。提交 `70e80f8` 固定原行为并保留红测，`c00dcf7` 解耦 Qt 并修复重定向和缺失 SSE 终点被当作成功的问题。
- M2-C/D 已接入 v2 协议和正式 DeepSeek 网络链路。Mac 无 Qt 套件 18 项通过，Vitest 13 项，Chromium 5 组。首次 Windows 原生试次完成中文流、上下文、取消、错误和桌宠握手。进入深色场景时输入焦点未确认，未达到长测。后续依据窗口焦点、目标命中和失败截屏复测。
- M2-E/F 已验收。原版 Windows Python 571 项通过，新版 Windows AMD64 Rust 16 项通过，无 Qt 契约在 Windows 17 项、Mac 18 项通过。冻结服务完成 103 次正常请求、30 次取消、20 次预期异常和 3 次崩溃恢复。真实 TLS 回环试验补验了证书校验及嵌套错误分类。
- Windows 11 ARM64 来宾以 200% DPI 运行 AMD64 应用。30 分钟试次完成 110 轮交互，232 个追踪进程全部结束。最终生产 ZIP 在 Windows 中文路径解包核验 86 个载荷及 62 个 AMD64 文件，原生凭据提示、桌宠与托盘退出补验通过。Mac 桌面已交付测试包、SHA-256 和原生预览。证据及限制见 [M2 报告](baseline/migration/m2/REPORT.md)。M3 待明确启动。

## M1.2 来宾独立验收 · 已有条件封板

- 最终包 0.2.2 已在 Windows 中文目录核对 73 个载荷、52 个 AMD64 PE32+。Windows AMD64 Rust 14/14，真实包装后的 Python 合成流与 C# 命名管道全链冒烟通过。随包 C# 测试路由及 Python 故障开关已移除，独立保留故障夹具。
- 旧 P7 GUI 全部通过，连续托盘 30/30。最终主程序通过 20/20 轮窗口操作和固定种子 3/3。A、B、C 分别有一批 20/20，140、180、200 个已识别进程分别全部结束。B/C 使用最终完整 ZIP。最终包宿主异常终止与独立持流退出通过。
- 最终包持续交互单次 1,860.972 秒，23 轮，4 次托盘恢复及桌宠重连，正常托盘退出，68 个已追踪进程全部结束。旧候选的桌宠覆盖通知区和两次导航失败单列，未拼接时长。M1.1 的 60 分钟后台待机证据保留。
- 原 Windows Python 551 项通过，3 项夹具专项补跑均通过；桌宠 98，桥接 93。前端 Vitest 11、Chromium 5，Mac 运行器 13 与 Python 工作进程 2，Windows 来宾 6。证据及试次归档见 [M1.2 验收报告](baseline/migration/m1.2/REPORT.md)。
- 分支 `feat/modern-stack-migration`。0.2.1 与 `4716f2b`、基线标签仍可回滚。Mac 桌面最终包日期为 2026-12-04。验收系统 DPI 为 200%，物理 AMD64、其他 DPI、混合 DPI、跨用户 ACL、真实输入法/麦克风/付费 API 等留待独立验收。下一步在用户审核后按 [迁移计划](MIGRATION_PLAN.md) 的 M2 契约入口开始，保留现有 Qt 适配器。M2 尚未实施。

## M1.1 基础架构稳定性与验收 · WIP

- 分支 `feat/modern-stack-migration`，承接 `9971b5b`。回滚标签 `baseline/modern-stack-m0` 指向 `5e0aea0`。原有两份未跟踪 VM 脚本保留。
- 旧版托盘修复 `f848a1a`。原 QAction 经 UIA 触发后未收起菜单，下一次右键打到了残留 Qt 弹层。Qt 回归先红后绿。重建 P7 后有一轮连续完成 26 次显隐，第 27 次仍未定位菜单项。防止 Explorer 改动图标坐标后的探针修正已使 P7 原 7 项全部通过。后续专项分别完成 10 和 11 轮，下一轮都在发出右键前未获得稳定的 Explorer 命中。30 轮仍需复跑。
- 新版窗口问题定位到直接 Win32 显示绕过 Tao 的 VISIBLE 标志。框架再执行最大化时重新隐藏已唤出窗口。由 Tauri 维护焦点和可见状态后，完整原生单轮通过，含被动唤出、真实输入、最大化/还原、八向缩放、两个 Sidecar 与托盘退出，代码 `7bf3dfa`。20 轮专项还缺绿色结果。
- 退出门闩和自有 Job 已进入 0.2.1，WebView2 无进程名清理。已验正常退出和宿主强制终止时观察到的进程身份及实际退出时间。原始匿名残留试次不可追溯。Rust 13、桌宠 98、桥接 93、Windows 旧 Python 554、Vitest 11、Chromium 5 通过。
- M1.1 两个桌面 ZIP 已形成。最新候选 Windows 中文路径解压逐个核验 73 文件。隔夜后台采到 40 个完整分钟，随后原桌宠收到桥接退出请求并被同一宿主下的新实例替换。该轮未达到 60 分钟，未进入 30 分钟交互。12 月 3 日复测已采满连续 60 分钟，唤回后重新确认原桌宠可信。交互短测 4 轮后正常退出，较长试次完成 41 轮及 8 次桌宠重连，采样 25 分钟后在主题切换处失败。连续窗口专项完整通过 2 轮，第 3 轮未取得通知区命中。A 组 20 次含 15 次正常退出和 5 次探针失败；B 组 20 次均正常退出。C 组 20 次含 16 次正常退出和 4 次探针失败。三组共核对 520 条结束的进程身份。30 分钟交互、A/C 未完成的正常退出与 20 轮窗口仍需继续。仅一个交互会话，未变更真实 200% 系统缩放。证据详见 [M1.1 报告](baseline/migration/m1.1/REPORT.md)。M2 待明确授权。

- 最新补验的浅深、紧凑、最大化/还原和暗色对话框已实际看图，12 月 3 日 M1.1 预览 ZIP 已交付。A/B/C 每组均已补采可见和隐藏各 60 秒。两次补充正式交互分别完成 28 轮和 27 轮，分别止于滚动和主题选中断言。严格通知区图标身份的 A 组短测 5/5 正常退出。随后 Parallels CLI 返回 Invalid argument。重新检查发现来宾曾有两个测试探针同时运行，一个测试宿主脱离了已退出的探针。按本轮专用身份清理后，确认没有遗留。已加 Windows 会话互斥，8 条进程实测通过；补验使用互斥串行，最新短测完成两轮并正常退出，正式试次仅达到 5 轮。主机负载过高后 Parallels 传输再次失败，本批结果已归档。下次先执行来宾身份/会话检查，在专用且稳定的交互会话补旧托盘 30 轮、新窗口 20 轮、持续交互 30 分钟和 A/C 的正常退出矩阵。末次来宾检查没有遗留测试探针或本轮测试宿主。

- 高负载补验仍在原断言下执行。A 组 20 次启动有 16 次正常退出。一次退出超时另列，3 次未获得编辑框。C 组高负载 20 次有 2 次正常退出，另有两个明确身份的 WebView2 后代超过诊断观察窗口后才退出。常驻 UIA 探针的两次独立协议验证都未按原查询时限返回，已撤回实验代码。保留原有单次查询和安全前景检查。

## M1 现代桌面基础工程 · 部分通过（WIP）

- 分支 `feat/modern-stack-migration`。回滚标签 `baseline/modern-stack-m0` 指向 `5e0aea0`，保留旧提交、生产源码及两份用户已有的未跟踪 VM 脚本。M1 基础检查点为 `1f35c70`、`fa0601b`、`e43eaeb`、`e92c45f`。
- Windows ARM64 用户会话内的 AMD64 Rust 1.100.1、MSVC 14.44 和 Windows SDK 10.0.26100.0 成功构建 Tauri 0.2.0。主程序、冻结 Python、原 WinForms 桌宠及随包原生库均检查为 AMD64。测试包在 Windows 中文路径解压，73 个载荷文件逐个复核 SHA-256。
- 实测系统 200% 下的原生 WebView2 中英文、全局快捷键显隐和冲突重试、可关闭与恢复的置顶、不抢焦点和主动输入激活、单实例、紧凑窗口、最大化/恢复/最小化、八向缩放、最小尺寸、窗口位置恢复和托盘退出。A/B/C 三组独立正常退出，这些独立补验的后代在主进程结束后 0.5 秒内清空，其他性能试次仍偶见退出 3 秒时活跃后代。
- React → Rust → 冻结 Python → WebView2 流式合成消息实测。Rust → 原 C# v1 命名管道保持握手、现有桌宠显隐、气泡测试及重连。Mac TypeScript、ESLint、前端构建通过，Vitest 11 项、Chrome 交互 5 组通过。Windows Rust 格式、Clippy、9 项测试通过。原 Windows Python 553 项、WinForms 桌宠 98 项、桥接自检 93 项通过。已记录早期并行自检及 GUI 工具定位的失败过程。P7 旧成品 GUI 当前复跑 5 项通过，通知区第二次显隐失败，正常退出用例未到达。
- A/B/C 各测 5 次启动与至少 60 秒空闲；另采到虚拟 GPU 可归因的 WebView2 整数读数，整棵进程树 GPU 与原生动效逐帧耗时仍无可靠数据。依赖审计状态及版本见 [供应链](SUPPLY_CHAIN.md)。Mac 桌面提供本日的原生预览 ZIP、Windows x64 测试 ZIP 和 SHA-256，证据集中在 [验收](baseline/migration/m1/REPORT.md)、[性能](baseline/migration/m1/PERFORMANCE.md) 和 [预览对照](baseline/migration/m1/PREVIEW.md)。
- 下次补验 M1，先使用允许注销的专用 Windows 测试会话，记录显示设置并补跑 100%/125%/150% 原生 GUI，结束后恢复设置。再定位旧版托盘第二次显隐失败、最后一个活跃后代及最大化还原标题控件的间歇问题，补应用开关与桌宠气泡真实画面、完整 GPU/动画帧及长时数据。现有带业务的旧版本继续作为回退点。M2 待用户明确启动。

## M0 现代化迁移 · 基线与可行性报告完成

- 在 `feat/modern-stack-migration` 工作，回退标签 `baseline/modern-stack-m0` 指向 `5e0aea0`；`app/`、`pet-src/`、`protocol/`、旧包和原开发分支保持为独立基线。旧 Python 553 项证据已核对复用；M0 重跑桌宠 98、桥接 93，均通过。
- 隔离前端已构建，原型检查点 `c6796bb`。Chrome 交互检查 4 组通过，Windows Edge 2× 浅/深实际渲染已自审；Win32 独立探针验证 DPI 192、无激活置顶、坐标变化和跨进程快捷键 1409。Windows Python 模拟流夹具 3 项通过。
- Tauri 原生壳为 WIP。已实际尝试 AMD64 构建并定位到本机 Cargo 缺失；Windows 侧缺 Rust、MSVC 和 SDK。未生成新 PE。`.NET 10` 副本还原成功，试编译在 `System.Web.Script.Serialization` 处出现五项同类错误，未改生产桌宠。
- 三次旧包启动中位 6.25 秒、桌宠握手 12.406 秒，同 VM 的 CPU、工作集、句柄和 GPU 缺口记在 [M0 验收](baseline/migration/m0/REPORT.md)。桌面预览与浏览器构建均为合成/静态产物。恢复入口为 [迁移方案](MIGRATION_PLAN.md) 与 [架构](ARCHITECTURE.md)，决定 159–162；等待用户明确开始 M1 并授权补齐所需工具。

## Codex 接管 · P6 已整合，P7 Windows x64 已交付

- **当前分支** `feat/naiwa-fusion`。P6 实现 `49f2afb`，P7 实现 `11c618a`，随包使用与许可说明 `98a836e`。两份用户已有的未跟踪 VM 脚本仍保留。
- **P6 原生联调** 6 项通过。覆盖本次子进程身份、单托盘、截图隐藏和回执、窗体手动显隐、重启与退出、独立桌宠保留、父进程丢失清理。新增托盘项曾导致隐藏动作进入退化菜单，已改为仅在连接后插入，原功能断言不变。[整合证据](baseline/p6/SUMMARY.md)
- **P7 最新验收** Windows Python **553 通过、0 失败、0 跳过**（332.213 秒）。C# Release 退出 0，0 警告和错误，桌宠 98 PASS、桥接 93 PASS。主程序、桌宠、附件解析器的 PE 均为 AMD64。冻结版旧附件入口误调用主 exe，现由随包独立解析器处理，Unicode 合成文件、只读和拒绝敏感名称的实测通过。中文解压、双进程、缺少官网组件回退、语音运行库、快捷键、单实例及托盘显隐与退出等成品检查 7 项通过。[发布验收](RELEASE_REPORT.md)
- **交付** Mac 桌面 `奶蛙的荣光-1.0.0-Windows-x64`。主包与官网组件各有 SHA-256。第 8 批为最终融合托盘的浅深与缩放预览，总预览另收录 P4 动效和 P5 快答气泡。
- **边界与接续** 物理 x64、Windows 10、真实 100% 系统 DPI、真实混合 DPI、长时间稳定性、真实开机自启、真实账号或麦克风及独立干净 Windows 系统仍待验证。复刻当前成品使用 `app/build/build.ps1`、`app/build/package.ps1` 和 `tools/vm/release_smoke.py`，环境及限制见发布报告。设计决定见 157–158。

- P5 人设已接入配置、设置和两条应用内 API 请求流程，代码 `fb2edd6`。默认「池边同桌 · 轻度」，三种风格可切换，可编辑和恢复默认，旧配置缺项读取默认。搜题与屏幕识别只对成功回答检查思路、步骤、答案顺序，缺项只记录固定事件与来源。Windows 人设与个性化定向 23 项通过，Windows 全量 **540 通过、0 失败、0 跳过**（222.743 秒）。四组原生设置图已自审，见 [第 6 批](baseline/p5/persona-2026-11-29/README.md)。
- P5 快速对话 `c197ad2` 已验收。API 使用独立 `quick` 会话，官网只唤起原浏览器壳。Windows 原生合成联调 6 项通过，包含点击、回车、Esc、流式高度、切换主题、完整回答、停止、追问、断线和重连。Qt 界面和 API 工作线程分离，正文只在内存中保存。已修复原生重复操作遇到的线程异常和浅色输入场、首屏思考文字、深色气泡正文。Windows 全量 **544 通过、0 失败、0 跳过**（239.123 秒），C# Release 无警告，桌宠 98 PASS、桥接 91 PASS。证据和交付见 [第 7 批](baseline/p5/quick-2026-11-29/SUMMARY.txt)。
- 测试隔离核对发现 Windows .NET 的 `SpecialFolder.LocalApplicationData` 与试验进程的 `LOCALAPPDATA` 环境值不同。早期桌宠测试因此可能使用默认应用目录。已为桌宠测试入口加入独立配置和日志根目录，后续原生测试用合成测试目录；真实配置没有作为排查素材读取。

- 融合仓库是 `~/Documents/naiwarongheban/merged`。导入目录中的 `ai desktop ` 和 `naiwa` 是上游。分支 `feat/naiwa-fusion`，接管起点 `2893623`。已核实历史提交 `2b6909a`、`1038612`、`ca08eaa`、`94b07af`、`74b521b` 均存在。既有未跟踪文件 `tools/vm/probe_corner.py` 和 `tools/vm/run_iface_tests.ps1` 保留。
- Windows 11 Pro ARM64 build 26200，用户桌面 Session 1，系统 DPI 192（200%）。原有 Python 3.11.9 AMD64、PySide6 6.12.0、.NET SDK 8.0.428 与 10.0.404、PortableGit 2.56.1 均可用。基线拷贝用 `git archive`，并在 VM 独立目录 `work/codex-naiwa/baseline-2893623` 测试，AppData 指向测试目录。共享目录直接运行 PowerShell 文件受执行策略限制，本次使用会话中逐项执行构建与测试命令，系统设置保持原样。
- 新基线结果：Python 517 项通过、0 失败、0 跳过（340.236 秒）；C# Release 构建退出 0，0 警告；桌宠 98 PASS、桥接 81 PASS，退出均 0。证据见 [接管基线](baseline/codex-2026-11-28/SUMMARY.txt)。桌宠当前 PE 机器码 `0x014C`（见 C# AnyCPU 工程配置），P7 须明确锁定 AMD64 并复查。
- 阶段核对：P0–P3 已有实现及历史证据，早期 P2 分层窗口的屏幕像素遗留仍在。P4 和 P5 已验收本轮约定范围。P6/P7 供应链锁定、性能位置和独立发布包见最新交接及 `SUPPLY_CHAIN.md`。
- P4 已完成本轮官网壳、托盘和消息框批次。官网壳复用令牌、角色图标、浅深主题、强调和动效设置，旧的脚本检查登录路径已停用。可选组件 `p4-1` 已在 Windows 构建、导入并做离线自检，清单哈希已固定。Windows 全套 **523 通过、0 失败、0 跳过**，代码提交 `4027ef6`、`1576c66`、`b4f5578`。证据和预览查 [第 4 批](baseline/p4/preview-2026-11-28-batch4/README.md)。
- 托盘在 Windows 实际 200% 用任务栏通知区隐藏图标入口弹出并点中「退出」。Qt 1×/2× 的浅深菜单与信息、警告、错误、遮罩均已渲染自审。修复文字折行、旧登录按钮隐藏后仍可触发、2× 托盘图标二次缩放。已迁移的识别、截图、同意、模型、裁剪与附件对话框继续回归。
- `61c3fe8` 接通 `bubble.event`。Windows 实际用户桌面用合成回答通过同一条经过身份核验的管道，验证设置访问、心跳、主题、点击区域、复制、定位主窗口会话、关闭、断线兜底和重连。修复旧监听缺少身份、无事件订阅、空闲被误判掉线、WinForms 气泡坐标和 200% 下操作重叠。P5 仍需快速对话和流式气泡。
- `166f361` 补完 P4 剩余动效。展开时保留紧凑布局，窗口高度依次为 150、268、536、648 逻辑像素。调整 Qt 布局限制和 size policy 的尝试无效。侧栏宽度通过裁剪容器变化，保留文字排版。修复重叠菜单淡入、提示文字裁切和滑块绘制。11 个场景 × 4 组 Windows 浅深与 DPI 渲染通过，已自行检查中间帧。已生成桌面第 5 批预览。
- 最终 Windows Python 全套 **533 通过、0 失败、0 跳过**（216.178 秒），其中官网相关功能与安全 39 项。C# Release 构建退出 0、0 警告，桌宠 98 PASS、桥接 84 PASS。原生鼠标气泡 5 项、托盘 1×/2× 弹出和点击退出通过，系统 DPI 固定 200%。`p4-2` 官网组件 AMD64、离线启动和中文目录导入通过。证据见 [第 5 批验收](baseline/p4/preview-2026-11-28-batch5/SUMMARY.txt)。真实 API、官网登录、系统缩放 100% 及物理 x64 未验证。
- 附件现有流程继续回归。DeepSeek 官方模型、价格、思考参数已查证，详见 `DEEPSEEK_FACTS.md`。现有附件继续本地解析，使用当前预算、价格估算与请求结构。
- 已回退的设置分页位移快照与透明状态直接隐藏守卫勿重复引入（见决定 60、111–115 及提交纪律）。

## 真实基线（2026-11-20 12:55，虚拟机实测）

| 套件 | 命令 | 结果 | 证据 |
| --- | --- | --- | --- |
| Python 全套 | `.venv\Scripts\python.exe -m unittest discover -s tests -v` | **332 tests，0 失败 0 跳过** | `docs/baseline/p3/suite-radius2/final2/python-tests.log` |
| 桌宠自检 | `奶蛙桌宠.exe --self-test` | **98 PASS，0 FAIL，RESULT PASS** | `docs/baseline/p3/suite-radius2/final2/pet-self-test/self-test.txt` |
| 桥接自检 | `奶蛙桌宠.exe --bridge-self-test` | **81 PASS，0 FAIL，RESULT PASS** | `docs/baseline/p3/suite-radius2/final2/bridge-self-test/bridge-self-test.txt` |
| C# 构建 | `dotnet build -c Release -t:Rebuild` | 0 退出码 | `docs/baseline/p3/suite-radius2/final2/dotnet-build.log` |

本轮开工前的真实状态（12:30/12:34 两次）：Python 325 项，第一次 1 项失败
（`test_bridge_streaming`，桌宠 exe 被占用导致复制失败），第二次 3 项失败
（桌宠 exe 以 -1 退出、自检无输出）。重启虚拟机后桌宠自检恢复 98/0，
随后全量恢复全绿、RESULT=PASS。两次失败均为虚拟机运行态，不是代码断言；
日志保留在 `docs/baseline/p3/suite-radius2/baseline{,2}/`。

运行入口：`tools/vm/run_all_tests.ps1`（构建 → 复制 exe → Python → `--self-test` → `--bridge-self-test` → `SUMMARY.txt`）。
同步入口：`tools/vm/sync-all.ps1`（Mac 工作树 → 虚拟机 `C:\Users\LOCAL_USER\work\merged`）。

说明：本次 Python 套件中两个 `test_pet_token_stdin` 用例**实际运行**（exe 在测试前已复制到
`pet-src\奶蛙桌宠.exe`），不再跳过。此前 P2a 日志的 2 个 skip 是“先跑测试后构建”的顺序造成的。

## P2b 阻塞项

| # | 任务 | 状态 | 证据 / 下一步 |
| --- | --- | --- | --- |
| 1 | 悬浮球用例竞态 | 已完成 | 根因：固定墙钟等待 Qt 动画（ARM64 模拟下动画时钟落后约 3 倍）。改为 `wait_until` 条件轮询。证据：`docs/baseline/p2b/race/README.md`；修复后单用例 30/30、全套 300 项 6/6 |
| 2 | `tools/run_all_tests.ps1` | 已完成（基线已用它跑通） | `tools/vm/run_all_tests.ps1`；0 失败 0 跳过时退出码 0 |
| 3 | 桥接自检 76→72 差异 | 已完成 | 实测 P2a 79、P2b 81，无断言消失，仅新增 2 条气泡断言；72 条旧日志是异常中止。见 `docs/baseline/p2b/bridge-diff.md` |
| 4 | 桥接待机性能 | 已完成 | 无客户端 7–9%、有客户端 5.6%、240s 长测 4.6%、无响应 0；与原版/P2a 同量级。见 `docs/baseline/p2b/perf/README.md` |
| 5 | 气泡字体缓存与 GDI 压力 | 已完成 | 修复桥接线程直接操作 WinForms（stream 断管根因）；缓存 5 个 Font 并释放；15 分钟压力 GDI 46、句柄稳定。见 `docs/baseline/p2b/gdi/README.md` |
| 6 | capture 看门狗自动化测试 | 已完成 | `--capture-watchdog-ms` 测试钩子；300 ms 超时 359 ms 触发、断线恢复、默认 10 秒均通过。见 `docs/baseline/p2b/watchdog3/README.md` |
| 7 | 气泡场景截图 | **部分完成**：离线渲染 5 张已看并修复 4 个排版问题；屏幕像素未验证 | `docs/baseline/p2b/bubbles/README.md`；屏幕抓取问题见 `SHOTS-BLOCKED.md` |
| 8 | capture.hide 对比图 | **未验证（屏幕抓取阻塞）** | `tools/vm/hide_compare.py` 已就绪，待显示恢复后运行 |
| 9 | 气泡 CPU 数据 | 已完成 | 气泡静止 9.58%、流式 18.71%（60 秒各一组）。见 `docs/baseline/p2b/cpu/README.md` |

## 防回归保护（第 5 项）

| 项 | 状态 | 证据 |
| --- | --- | --- |
| 高频 show/append/hide 回归测试 | 已完成 | `app/tests/test_bridge_streaming.py`；60 轮 × 5 命令，校验无异常、进程存活、`bubble.query` 内容一致 |
| UI 线程静态检查 | 已完成 | `app/tests/test_bridge_ui_threading.py`；4 条规则含反面样例 |
| 全套结果 | 305 项 0 失败 0 跳过 | `docs/baseline/p2b/suite-new-tests/suite-01.txt` |

## 自动验收工具（第三步）

| 任务 | 状态 |
| --- | --- |
| `tools/vm/acceptance/` 一条命令复跑 | 已完成（9 项 pass；菜单/喂食未覆盖） | `docs/baseline/p2b/acceptance/README.md` |
| 屏幕视觉类验收 | 待抓取恢复 | 见该 README 的“待屏幕抓取恢复后验收”栏 |

## P3 设计规范与主题（第四步）

| 任务 | 状态 | 证据 |
| --- | --- | --- |
| DESIGN_SYSTEM.md + 令牌唯一源 + 对比度测试 | 已完成 | `docs/DESIGN_SYSTEM.md`、`ui/design/tokens.json`、`tools/gen_tokens.py`、`app/tests/test_design_tokens.py`（5 项） |
| 主题切换（浅/深/跟随系统） | 已完成（模块 + 测试；主窗口接入在 P4） | `ui/design/theme_manager.py`、`test_theme_manager.py`（4 项） |
| 窗口控制黑白单色 | 已完成（组件 + 预览） | `LineIconButton`、预览标题栏 |
| 图标与组件库 + 画廊 | 已完成 | `ui/design/components.py`、`gallery.py`、`previews/gallery-*.png` |
| 关键界面静态预览（18 界面 × 浅深 × 100/200%） | 已完成 | `docs/baseline/p3/previews/1x|2x`、4 张总览 |
| 透明度规则与可访问性测试 | 已完成 | `transparency/*.png`、`test_design_accessibility.py`（4 项） |
| 全套测试 | 318 项 0 失败 0 跳过 | `docs/baseline/p3/suite/suite-01.txt` |

## P3 收尾 v1（已推翻）

- 旧方案：`window 27 / container 14 / control 16 / bubble 14 / checkbox 4 / scrollbar 4`，
  参考图实测值照抄；用户实看后否决（窗口仍过大、侧栏选中条直角）。
- 旧证据保留：`docs/baseline/p3/previews/`、`docs/baseline/p3/suite-radius/`。
- 旧测量误差 2–3.5 px 被用户判定不可接受，方法已替换（见下）。

## P3 收尾 v2：统一 base = 14（2026-11-20）

- **唯一令牌** `radius.base = 14`；窗口、卡片、面板、对话框、气泡、按钮、输入框、
  选中条、页签、分段、下拉、列表项、菜单项、工具提示、进度条全部使用它。
  小元素按 `min(base, 较短边 // 2)` 收窄（开关 12、滑块柄 8、进度条 4、
  滚动条 3）；复选框按用户决定保留 4 px 功能例外；嵌套内层 ≤ 外层；截图选框直角。
- 侧栏选中条改为 `RoundedItemDelegate` 自绘（Qt 原生 item 选中不遵守 QSS
  border-radius）；焦点环、滑块焦点环、分段首尾、C# 气泡半径同步。
- 窗口预览用 `ui/design/window.py` 在纯色衬底上合成（浅 #BFBFBF / 深 #3A3A3A），
  外框半径 14；深色不再用黑底导致角落看不见。
- 测量：窗口取实际 `QPainterPath` 的 45° 对角线交点；QSS 控件用覆盖度亚像素
  边缘拟合。1x：card 14.06 / button 14.07 / input 14.07 / window 14.00 /
  list-item 14.21；2x：14.09 / 14.09 / 14.09 / 14.00 / 14.02。
  最大误差 0.21 px（1x）、0.09 px（2x），均 ≤1 px。证据
  `docs/baseline/p3/radius-v2/measure-{1x,2x}.json`。
- 自动测试：`test_radius_tokens.py`（8 项）、`test_corner_radius.py`（2 项）、
  `test_rendered_corners.py`（3 项：全部预览控件外角、选中条、分段外轮廓）。
- 预览与对比：`docs/baseline/p3/previews-v2/`（浅/深 × 1x/2x，含 gallery）；
  `docs/baseline/p3/radius-v2/compare-{main,settings,others}-{light,dark}.png`。
  BEFORE 从 160cd61 的预览合成旧窗口半径 27，AFTER 为本轮 14。
- 全套：**332 项 0 失败 0 跳过**、桌宠 98、桥接 81、构建 0
  （`docs/baseline/p3/suite-radius2/final2/SUMMARY.txt`）。
- **用户已决定并实现**：列表行高 32 px，选中条 14 px 且点击目标达标（新增
  `test_list_rows_meet_min_target`）；复选框保留 4 px 功能例外
  （`radius.checkbox`），单选仍为圆形。

## P4 主窗口（2026-11-20，已完成）

- **多会话存储（仅内存）**：`services/conversation_store.py`；来源 quiz/assistant/
  quick/recognition 决定提示词；`ChatSession.display_messages` 保留截图缩略图；
  退出即清除。Qt 助手会话登记到同一 store；Qt 助手气泡新增“在主窗口查看”。
- **主窗口布局**：左侧栏 260 + 主区顶栏/消息区/输入区；顶栏控制顺序为
  隐藏到托盘、最小化、紧凑、置顶；窄于 720 px 侧栏收起为覆盖层（遮罩）；
  紧凑模式只留顶栏 + 单行输入。焦点顺序见 DESIGN_SYSTEM §14，测试覆盖前四段。
- **测试**：`test_conversation_store.py`（9）、`test_main_window_sessions.py`（17）、
  `test_chat_shell_edges.py`（2）、`test_chat_session.py` 新增 2 项；
  Python 全套 **373 项 0 失败 0 跳过**。
- **气泡内层边框移除**：`MarkdownView` 的 frame/lineWidth 归零、viewport 背景透明，
  外层气泡 1px 边框和内边距不变；像素测试确认只有一层边框，文字位移 1px。
  证据：`p4/compare-bubble-{light,dark}.png`、`p4/bubble-before/`。
- **贴边/分隔线修正（2026-11-20 下午）**：侧栏改为全出血背景
  `chat/backdrop.py`（左/上/下贴窗口，左角 14 圆角，右侧直立分隔），
  顶栏/输入区横线由 `chat/chrome.py` 从分隔线画到窗口右边缘；内容外边距
  不变（logo (24,24)、输入 x=286 经像素测试校验）。底栏文案在逗号处换行，
  消除孤字“存”。证据：`p4/compare-edge-{light,dark}.png`、
  `p4/edge-before/`、`p4/1x|2x`；像素检查 `test_chat_shell_edges.py`。
- **渲染证据**：`docs/baseline/p4/{1x,2x}/`，浅/深 × 100/200%，9 个状态：
  `wide-empty`、`wide-sessions`、`wide-long-answer`、`wide-streaming`、`wide-error`、
  `wide-image`、`narrow-empty`、`narrow-overlay`、`compact`。
- **看图后修掉**：标题 tooltip 残留、长回答气泡宽度不足/高度裁切、代码“复制”蓝色
  链接改为按钮、深色覆盖层透明与遮罩 alpha、深色 2x 截图状态崩溃（示例图改为
  180×110）、顶栏置顶失败误写状态文字。
- **P2 遗留已补验**：右键菜单置灰/可用（7 项 0/1）与拖文件喂食（回收 +1、
  饥饿 +1、文件消失）均 PASS，证据 `docs/baseline/p4/p2-leftovers/`，
  运行 `tools/vm/run_p2_leftovers.ps1`。
- **已知未完成**：C# 桌宠 `bubble.event` 未接入 Python 事件循环（Qt 助手已接入）；
  设置页仍是旧深色样式，主题开关控件随设置页迁移。

## P4 设置七页（2026-11-20，已完成）

- 左侧 7 项导航 + 内容列；导航全出血到窗口左/下边，分隔线连续；底部返回/保存
  固定在内容列。窄于 860 px 收成顶部可滚动页签（不截断），隐藏导航背景。
- 页：接入与模式、快捷键、外观、识别与语音、个性化、桌宠、人设占位。
- 主题：`AppConfig.theme` light/dark/system；选择即预览，取消恢复，保存持久化，
  启动应用；跟随系统监听 colorSchemeChanged。
- 桌宠页：大小/声音/音量/静音/开机自启/全屏隐藏/单击行为/双击动作/单击延迟
  250–600；`pet.query`/`pet.set` 读写；未连接整页置灰并可重连；开机自启写
  主程序启动项并移除桌宠旧项。C# 新增 autohide/click_chat/
  double_click_actions/click_delay_ms 键。
- 测试：`test_settings_redesign.py`（9 项：导航、主题、桌宠、32×32 点击目标、
  键盘、底栏独立滚动、导航背景）、`test_startup_entry.py`（3 项：主程序启动项
  写入并移除桌宠旧项、关闭时删除两项、非 Windows 无操作）；全套 **376 项
  0 失败 0 跳过**，桌宠 98、桥接 81
  （`docs/baseline/p4/settings/suite-final4/SUMMARY.txt`）。
- 证据：`docs/baseline/p4/settings/{1x,2x}`（7 页 × 宽/窄 × 浅/深 × 100/200%，
  56 张）、`overview-{light,dark}.png`、`settings-connected/`（桌宠桥接联调 8 张）、
  `probe_pet_settings.py` 实测 PASS。README 在 `docs/baseline/p4/settings/README.md`。
- 看图修掉：导航文字/选中态模式、底栏跨整窗、窄屏残留导航竖线、复选框圆形、
  多个控件点击目标不足 32、主题只保存后生效；桌宠未连接时表单原先看不出
  禁用（滑块柄/标签仍为正常色），改为 `textDisabled`/`border` 令牌并同步
  滑块初始值（100/70/350 ms），避免显示值与滑块位置不一致。

## P4 视觉系统返工（2026-11-20，进行中）

- 按要求停下 bubble.event 和后续界面，先返工视觉系统与已做界面。
- 令牌改为三层表面（L0 `bg` / L1 `surface` / L2 `surfaceAlt`）、`borderStrong`
  控件边、`hover`/`pressed`、`well`、`shadow`；文字类型、页面/卡片/行间距
  令牌化；复选框 4px 例外撤销，布尔设置改用开关。
- 设置页：标题 + 分组 L1 卡片 + 行分隔 + 右对齐控件；导航 240px 带图标、
  未选中也有 1px 边框；底栏铺满右/下边；顶栏显示“设置 / 当前页名”；
  左上残块根因已定位并修复（根布局 12px 边距 + 232px 导航背景）。
- 主窗口：会话行、清空、人设/设置、顶栏图标、输入区按钮全部静止轮廓；
  状态卡 L1；气泡/代码块层次更新；滚动条自绘圆角。
- A/B 预览与选择 A 的理由：`docs/baseline/p4/design-ab/README.md`；
  证据在 `docs/baseline/p4/design-ab/`（设置 56 张、主窗口 36 张、画廊 4 张、
  前后对比 6 张）。
- 新增/更新测试：`test_surface_system.py`、`test_rendered_corners.py`、
  `test_corner_radius.py`、`test_settings_redesign.py` 等。最终全量
  `design-ab/suite-final3/SUMMARY.txt`：**382 项 0 失败 0 跳过**，桌宠 98、
  桥接 81、构建 0，`RESULT=PASS`。

## P4 风格研究与应用（2026-11-21，已完成）

- 逐张查看 Claude / Codex 桌面截图，测量并写 `docs/STYLE_REFERENCE.md`；
  虚拟机实测 Microsoft YaHei UI、Segoe UI Variable Text、Cascadia Mono 均存在。
- 调色 A/B（纯中性 vs 微暖中性）：选**微暖中性灰**；消息样式 A/B（外框气泡 vs
  无框正文流）：选**无框正文流**。理由见 `docs/baseline/p4/style-study/README.md`。
- Composer：L1 大圆角卡片 + 内部多行输入 + 底部工具栏；最大宽度 760，与消息列
  一致并居中；提示在卡片外。空会话改为品牌 logo + 问候 + 3 个示例芯片，点击只
  填入输入框不发送，来源不同示例不同。
- 设置页：导航 240px 从窗口最顶边铺到最底边，顶栏只覆盖内容列并显示页面标题；
  内容列 720 居中；卡片内长提示改 well 无边框提示块，页面级提示保留边框。
- 助手消息改无框正文流 + 24px 头像；代码块拆为独立卡片（语言 + 复制头）；
  表格加边框/内边距；用户消息仍右对齐反色气泡。
- 动效：侧栏浮层 150ms 滑入/滑出，读取 Windows 减少动画；空闲 CPU 新旧各
  2 次采样在 0.18–0.37% 噪声内，未增加，证据 `style-study/idle-cpu.txt`。
- C# 气泡从同一令牌生成颜色/圆角/字号/字体常量。
- 证据：`docs/baseline/p4/style-study/`（调色/消息 A/B 24 张、设置 56 张、
  主窗口 36 张、画廊 4 张、对比/总览/2× 裁图），最终套件 `suite-final3`：
  **Python 387 项 0 失败 0 跳过**、桌宠 98、桥接 81、构建 0，`RESULT=PASS`。

## P4 动效系统（2026-11-21）

- `MotionService`：instant/fast/base/slow = 0/120/180/260ms，enter/exit/standard
  三条 Bezier；keyed retarget、可打断、测试时钟、减少动画倍率 0、活动定时器
  在空闲时停止。外观页新增“界面动画：跟随系统/开启/关闭”，保存 `motion_mode`，
  Windows 设置变化用原生 WM_SETTINGCHANGE 过滤器刷新。
- 已落地：图标悬停/焦点、开关、分段、设置/会话导航指示块、侧栏浮层、窗口显隐、
  主题快照淡化、Composer 高度、发送/停止交叉淡化、复制勾、平滑滚轮、对话框
  淡入、C# 气泡 alpha+6px。GIF/帧序列在 `docs/baseline/p4/motion/`。
- 未完成：QSS 按钮/输入控件补间、主窗口↔设置、设置分页 8px 上移（残影回退）、
  紧凑/侧栏宽度、消息入场/思考点/回到底部/截图缩略图/会话增删/芯片错峰、
  菜单/下拉、滑块/进度/状态点、窗口 0.98 缩放、对话框缩放、C# 高度/状态叠加层；
  逐项在 `motion/README.md`。
- 验证：`test_motion_service.py`（6 项）覆盖三帧、retarget、500 次打断、减少动画、
  终态/定时器；全套 **394 项 0 失败 0 跳过**、桌宠 98、桥接 81、构建 0，
  `motion/suite-final4/SUMMARY.txt` PASS。离屏帧耗时 p95：switch 0.32ms、
  segmented 0.64ms、设置导航全窗 19.11ms；动画版空闲 CPU 0.000%。

## P4 柔和配色、头像与附件解析（2026-11-21）

- 控件改为灰色状态：control/controlHover/controlPressed/controlDisabled/
  controlBorder，主按钮与选中改暖炭灰，focus 改柔和 2px 环；测试强制
  control/surface ≥1.15、border ≥1.3、正文 ≥4.5、反色 ≥7、focus ≥3。
- `AnimatedButton` 自绘按钮；设置页按钮换用；保存显示“已保存 ✓”；侧栏清空
  24px、人设/设置图标居中、置顶提示说明状态。
- 头像：AI/空状态/状态卡品牌 logo，用户线性人物；自定义头像未接入。
- 附件解析模块 `services/file_attachments.py` + 55 项测试：文本/CSV/Office/
  ZIP/基础 PDF/图片描述符，安全限制、敏感文件、提示词隔离；**UI 未接入**。
- 全套 **450 项 0 失败 0 跳过**、桌宠 98、桥接 81、构建 0，
  `color-review/suite/SUMMARY.txt` PASS。
- 配色预览在 `docs/baseline/p4/color-review/`；完整状态矩阵、AnimatedInput、
  附件 UI/子进程/同意门仍未做，见该 README。

## P4 柔和配色返工（2026-11-21）

- **三档强度**：`轻 / 更轻 / 极淡` 完整令牌在 `tokens.json →
  controlEmphasis.presets`，生成到 `theme.EMPHASIS`；
  `ThemeManager.set_emphasis()` 即时切换；设置 → 外观新增“控件强度”三选一，
  即时预览并保存 `control_emphasis`。默认 **更轻**（极淡在纯页面底色上
  按钮/分段形状几乎消失，更轻是“文字清晰且形状可见”的最淡一档）。数值：
  更轻浅色填充/表面 1.093、描边 1.113、选中暗 11.6%、主操作暗 18.3%、
  选中文字 9.46、主操作文字 7.52、焦点 3.10；深色对应 1.078/1.130/
  亮 12.4%/19.6%、10.67/7.97、9.44。
- **测试**：新增 OKLCH 色相/彩度、填充/描边上下限、三档选中/主操作亮度区间、
  按钮按下顺序、文字/焦点对比；新增 `test_animated_inputs.py`（输入框/
  下拉/多行文本的悬停与焦点补间、键盘焦点环、三档切换）。列表圆角测量改为
  读取 `accent`，外角测试在淡边与背景接近时用外部底色判定。
- **AnimatedInput**：QLineEdit/QComboBox/QPlainTextEdit/QTextEdit 自绘
  填充、边框、焦点环补间；滚动区在 viewport 上绘制；鼠标焦点无环。开关补
  悬停，分段补轨道悬停/按下，导航行补悬停与键盘焦点。
- **证据**：`docs/baseline/p4/color-review-v2/`（三档主窗口/设置并排、
  Composer 五态 × 三档、状态矩阵 6×12 浅深 ×100%/200%、2×/4× 区域裁图、
  前置版本对照）。看图后修掉：默认档选择、输入按下填充与页面重合、2x 矩阵
  DPR 错位、附件芯片被拉满、旧炭灰残留。
- **全量**：`color-review-v2/suite/SUMMARY.txt` — Python **458 项 0 失败
  0 跳过**、桌宠 98、桥接 81、C# 构建 0，`RESULT=PASS`。附件敏感文件
  符号链接用例在无 Developer Mode 的 Windows 上改用目录联接（junction），
  不再跳过。
- **未完成**：附件芯片只是配色替身（真实附件 UI/子进程/同意门在下一步）；
  会话行/导航行悬停仍是 delegate 即时切换；下拉展开层未入矩阵；离屏渲染
  不替代屏幕像素验收。

## P4 自定义头像（2026-11-22）

- 新增 `user_avatar_asset` / `naiwa_avatar_asset` 槽位与
  `personalization.avatars` 配置；设置 → 个性化 → 头像两行（预览、选择、
  恢复默认）。我的默认线性人物，奶蛙默认标题栏 logo；复用裁剪与安全重编码，
  1024 圆形遮罩、去元数据、草稿原子提交、旧资源清理。
- 消息/状态卡使用自定义头像（28px），空状态大 logo 仍跟随标题 logo；
  `load_avatar_icon()` 输出 1x/2x/3x，非方图中心方裁；`Avatar` 透明背景、
  圆形裁剪，无方角/黑边。
- 证据：`docs/baseline/p4/avatars/`（浅深 ×1x/2x/3x 对比、设置页、README）；
  测试 `test_avatars.py` 7 项 + 配置/设置测试；全量
  `avatars/suite/SUMMARY.txt`：**467 项 0 失败 0 跳过**、桌宠 98、桥接 81、
  构建 0，`RESULT=PASS`。
- **未完成**：非整数缩放（150%/250%）未逐一截图；真实照片取景由裁剪决定。

## P4 附件完整接入（2026-11-22）

- Composer 纸夹、整窗/Composer 拖放 + 圆角淡入提示、Ctrl+V 文件、芯片
  （类型/名称/大小/状态/token/删除）、详情/同意对话框、发送摘要与
  解析中禁用；紧凑/快捷对话不接入。
- 每文件独立子进程（10s 超时、384 MB Job Object + 工作集兜底、取消/崩溃
  隔离）；stdout 单行 JSON；路径/文件名/正文/异常不进结果或日志。
- 首次同意 `attachment_consent_version`；设置“文件”组可撤回；正文只在内存，
  切换/删除/清空/关闭释放；上下文 48k tokens 预算、旧附件块移除通知。
- 证据：`docs/baseline/p4/attachments/`（浅深界面面板、README）；测试
  `test_attachment_worker.py` 8 项、`test_attachment_flow.py` 12 项、
  `test_file_attachments.py` 55+1 项。全量
  `attachments/suite/SUMMARY.txt`：**490 项 0 失败 0 跳过**、桌宠 98、
  桥接 81、构建 0，`RESULT=PASS`。
- **未核实**：DeepSeek 官方最新上下文/价格/图片支持（网络阻断）；
  Job Object 路径内存结果码为 `error` 而非 `memory`（兜底路径为 `memory`）。

## P4 补完动画（2026-11-22）

- 新增：消息进入（opacity+6px，结束移除 effect）、三点思考（仅可见时
  60ms 定时）、回到底部按钮（淡入+上移，到底立即隐藏）、对话框
  0.96→1 缩放 + 淡入、主窗口↔设置与设置分页单快照交叉淡化（可打断、
  结束即销毁）、附件芯片 40ms 错峰淡入。
- 测试 `test_motion_extra.py` 6 项；GIF 在 `docs/baseline/p4/motion/extra/`。
- 测试卫生：新增 `tests/qt_cleanup.py`，在模块间关闭/销毁顶层控件并处理
  DeferredDelete，避免样式表重刷 1 万+控件导致套件变慢。
- 全量 `motion/suite-extra/SUMMARY.txt`：**496 项 0 失败 0 跳过**、
  桌宠 98、桥接 81、构建 0，`RESULT=PASS`。
- **仍未做**：窗口 0.98 缩放、紧凑/侧栏宽度、会话增删/清空、截图缩略图、
  下拉/菜单/工具提示、滑块/进度/状态点呼吸、C# 气泡高度/状态叠加层。

## DeepSeek 事实、附件费用与内存码（2026-11-22）

- `docs/DEEPSEEK_FACTS.md` 记录用户侧助手核对的官方信息（读取日期、来源、
  版本、模型/上下文/价格/峰谷时段），并注明 Claude 无法直接访问官方文档。
- 价格表移到可更新 JSON `app/src/ai_quiz_overlay/data/deepseek_pricing.json`
  （含来源/日期/币种/峰谷），代码只读取；新增 `services/deepseek_pricing.py`
  与北京时间峰谷/别名/节假日参数测试。附件提示显示
  “输入约 ¥Y（估算，以官方为准）”，只估输入、按缓存未命中。
- 附件文本预算默认 48k，设置 → 文件组可调 1k–200k；`config.attachment_token_budget`
  持久化，发送时使用。
- 附件详情新增“文件内容会留在上下文、后续追问重复计入输入费用”说明与
  “清除本会话的文件内容”按钮；清除后历史只留文件名摘要，当前芯片清空。
- 子进程 `MemoryError` 与工作集兜底统一为 `memory` 结果码；界面统一显示
  “内存不足”。`test_attachment_worker` 断言两条路径均为 memory。
- `test_chat_provider` 锁定请求体 `thinking={"type":"disabled"}`、`stream=True`。
- 预览包：`~/Desktop/奶蛙预览-2026-11-22.zip`（27 个文件，含 README 对照），
  仓库内说明 `docs/baseline/p4/preview-2026-11-22/README.md`。
- 全量见 `docs/baseline/p4/attachment-cost/suite/SUMMARY.txt`。

## P4 C# 气泡事件（2026-11-22）

- 新增 `PetBridgeListener`：后台连接/握手/读取 `bubble.event`，Qt 队列投递
  `copy/close/show`；未知动作忽略，不记录正文/路径。断线重连 2 秒退避，
  `stop()` 关闭管道并 join。
- `ApplicationController`：show 打开主窗口、copy 状态“已复制”、close 关闭
  提示；连接状态进状态栏；主窗口主题变化调用 `resend_theme`（有上次
  `bubble.show` blocks 才重发）。
- 测试 3 项通过。**未接线**：当前没有生产代码调用 `show_bubble`（Qt 助手
  气泡独立），真实 C# 管道联调未做屏幕像素验证。
- 证据：`docs/baseline/p4/bubble-event/README.md`。

## P4 旧界面统一新风格（2026-11-22）

- 屏幕识别预览、截图遮罩、官网风险、语音模型、个性化裁剪迁到新 QSS/令牌；
  去掉蓝紫玻璃，改用 `bg` 平面圆角；截图选框保持直角。
- 新增 `design/flat.py`；主窗口主题切换同时设置应用样式表，QMessageBox/QMenu
  跟随新令牌；`build_palette` 补 Link 颜色。
- 证据：`docs/baseline/p4/interfaces/`（浅深总览+单张+README）；127 项相关
  测试通过。**未覆盖**：官网浏览器壳独立窗口、真实屏幕托盘/消息框截图。
- 全量 `interfaces/suite/SUMMARY.txt`：**507 项 0 失败 0 跳过**、桌宠 98、
  桥接 81、构建 0，`RESULT=PASS`。

## 第 2 批预览包与当前状态（2026-11-22）

- 桌面预览包：
  - `~/Desktop/奶蛙预览-2026-11-22.zip`（前四步，27 个文件）
  - `~/Desktop/奶蛙预览-2026-11-22-第2批.zip`（界面统一 + 附件费用/DeepSeek 事实）
  - 仓库说明：`docs/baseline/p4/preview-2026-11-22/README.md`、
    `docs/baseline/p4/preview-2026-11-22-batch2/README.md`
- 已完成：C# 气泡事件监听/动作/主题重发/重连；旧界面去玻璃与新 QSS
  （屏幕识别、截图遮罩、官网风险、语音模型、裁剪、消息框/托盘菜单）；
  附件芯片换行与费用摘要；DeepSeek 事实/预算/清除内容/思考模式/内存码。
- 全量 **507 项 0 失败 0 跳过**、桌宠 98、桥接 81、构建 0，
  `interfaces/suite/SUMMARY.txt` PASS。
- **仍未完成**：剩余动画批次（窗口 0.98、侧栏/紧凑宽度、会话增删清空、
  截图缩略图、下拉/菜单/提示、滑块/进度/状态呼吸）；官网浏览器壳独立窗口；
  C# 气泡 `show_bubble` 生产接线与真实管道联调；`bubble.event` 屏幕像素验收。

## 细节修复（2026-11-22）

- 设置分段：轨道固定 36、行 ≥60、行内垂直居中；相邻轨道间距 ≥12px，
  不压分隔线；新增几何测试。
- 可分辨下限：底栏改 L1 背景；示例芯片用 `surface`、附件芯片用
  `surfaceAlt`、对话框 L1；次要按钮/取消/芯片填充明度差 ≥3%（测试），
  保留原有上限。
- 附件芯片：46px、文件名 12px 优先、大小/状态第二行、中间截断+悬停全名；
  错误态中性强调边框 + “!” + 加粗，无红棕彩色。
- 对话框：无边框圆角 L1、标题 16/600、正文 13/400、按钮右对齐；`exec`
  添加遮罩；预览合成轻阴影与完整遮罩；用户气泡改与选中态一致的 `accent`。
- 全量 `detail-fixes/suite/SUMMARY.txt`：**513 项 0 失败 0 跳过**、
  桌宠 98、桥接 81、构建 0，`RESULT=PASS`。

## 动画批次（2026-11-22）

- 新增：窗口 0.98→1 缩放（生产显示时；测试时钟/可打断）、截图缩略图淡入、
  状态点忙碌呼吸（仅可见时 60ms）、对话框遮罩淡入；此前已有消息进入、
  三点思考、回到底部、对话框缩放、主窗口↔设置/分页交叉淡化、芯片错峰。
- 证据：`docs/baseline/p4/motion/extra2/`（GIF/帧）；`test_motion_extra.py`
  10 项（含窗口缩放/遮罩/状态定时器/缩略图）。
- 全量 `detail-fixes/suite/SUMMARY.txt`：**517 项 0 失败 0 跳过**、
  桌宠 98、桥接 81、构建 0，`RESULT=PASS`。
- **仍未做**：紧凑/侧栏宽度动画、会话增删/清空、下拉/菜单/工具提示、
  滑块/进度条、C# 气泡高度/状态叠加层（P5）。这些不伪装为完成。

## 第 3 批预览包与第 1 步收尾（2026-11-22）

- 桌面预览包：`~/Desktop/奶蛙预览-2026-11-22-第3批.zip`（细节修复 + 动画，
  17 个文件，含 README 对照）；仓库说明
  `docs/baseline/p4/preview-2026-11-22-batch3/README.md`。
- 细节修复与动画批次已分别提交；全量 **517 项 0 失败 0 跳过**、桌宠 98、
  桥接 81、构建 0。
- 动画已完成：窗口 0.98、缩略图淡入、状态呼吸、对话框遮罩；之前已有
  消息/思考/回到底部/对话框缩放/页面交叉淡化/芯片错峰。
- **动画仍未做**：紧凑与侧栏宽度、会话增删清空、下拉/菜单/提示、进度条、
  C# 高度/状态叠加层；已列入第 3 步/ P5。
- 下一步：第 2 步官网浏览器壳/托盘菜单，然后第 3 步 P5 人设/快速对话。

## P4 剩余界面（下一步）

1. **下一步：剩余动画批次**（窗口 0.98、侧栏/紧凑宽度、会话增删清空、
   截图缩略图、下拉/菜单/提示、滑块/进度/状态呼吸、界面弹层）。
2. 之后：官网浏览器壳独立窗口统一风格；C# 气泡 `show_bubble` 生产接线与
   真实管道联调；C# 高度/叠加层放 P5。
2. `bubble.event`：C# 桌宠气泡的复制/关闭/在主窗口查看完整回答 → Python
   事件循环；`bubble.show` 的 `theme` 字段随主题切换重发。必须在 P5 前完成。
3. 再按顺序：屏幕识别预览窗 → 截图遮罩（选框保持直角）→ 同意弹窗
   （屏幕/语音/官网）→ 模型下载 → 个性化裁剪 → 官网浏览器壳 → 托盘菜单。
3. 每个界面从一开始遵守新的三层表面/静止轮廓/圆角/文字层级规则；迁移一个提交
   一次、更新本文件、出浅深 × 100%/200% 渲染图并自审。

## 最新全量结果

`docs/baseline/p4/color-review-v2/suite/SUMMARY.txt`：
**458 项 0 失败 0 跳过**，桌宠自检 98 PASS、桥接自检 81 PASS、C# 构建 0，
`RESULT=PASS`。上一轮 `color-review/suite` 的 450 项是本次配色返工前的状态。

## 环境状态（2026-11-19 15:2x）

- 虚拟机显示链路不稳定：`prlctl capture` 在 15:00 后多次返回全黑，
  并出现 `PRL_ERR_IO_STOPPED`；重开 Parallels Desktop 后短暂恢复，
  随后又黑屏。`prlctl exec` 也间歇报 `PrlJob_GetResult: Invalid argument`。
- Windows 内部状态正常：`WinSta0\Default`、Session 1、DISM 分辨率 1800×1130、
  dwm/explorer 均在运行。
- 即使截图正常，桌宠与气泡（`UpdateLayeredWindow` 分层窗口）也不出现在
  `prlctl capture`、GDI(+CAPTUREBLT)、`PrintWindow` 的结果里；P2a 旧版同样。

## 下一步

1. 恢复虚拟机显示：在 Mac 上关闭并重新打开 `Windows 11.pvm` 窗口，
   再运行 `prlctl capture` 验证普通窗口可见。
2. 显示恢复后运行任务 7/8 的现成工具：
   `tools/vm/run_scenarios.ps1`、`tools/vm/hide_compare.py`。
3. 之后按第四步进入 P3；P3 的静态预览同样依赖截图，需先解决显示问题。
