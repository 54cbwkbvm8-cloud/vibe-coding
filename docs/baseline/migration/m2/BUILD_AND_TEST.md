# 构建与复测

复用 M1 已验证的 Windows 11 ARM64 交互来宾、Windows AMD64 Python 3.11、MSVC x64、Windows SDK、Rust 1.100.1 及 WebView2。M2 的 EXE 保留基础壳版本资源 0.2.2，ZIP 名称和 SHA-256 区分 M2 与 M1.2。构建过程使用独立源码镜像及测试配置。

在 desktop/naiwa 执行 npm 的 check、lint、test、build。Windows 延续 tools/build-windows.ps1，使用对应的 -Checks、-CompileOnly 开关和既有 -Workspace。旧 v1 Rust 套件继续使用 M1.2 的独立固定夹具。此夹具不随 M2 打包。

使用 tools/stage-ai.ps1 的 -Python 指定 AMD64 构建环境，-Output 指定组件工作目录。默认冻结生产入口，使用 -Acceptance 冻结独立的模拟 HTTP 入口。把选定模式的冻结目录放在 sidecars/python，保留原桌宠组件于 sidecars/pet，并复核它的可执行文件哈希与 M1.2 正式版一致。

运行 tools/audit-pe.py 的 --worker naiwa-ai.exe 检查机器码、PE32+ 和需要的子系统。用 tools/package-m1.py 的 --phase M2 和 --date 生成 ZIP、内部文件清单和外部 SHA-256。打包器仅允许使用 Certifi 正式 CA，检查调试和配置文件夹带。生产 ZIP 从 Windows 中文路径解压后逐项重新验证。

## 验收层次

- Qt 无依赖契约从隔离 Python 环境运行。将 PYTHONPATH 指向 app/src 和 app/tests，执行 test_ai_provider_contract、test_ai_execution、test_ai_service。
- 冻结工作进程矩阵由 tools/ai-worker-matrix.py 执行。固定种子 20412。本地 HTTP 经过正式 Provider，包含 100 次正常、30 次取消、20 次预期异常及 3 次模拟崩溃。崩溃后额外执行 3 次正常请求。
- 生产 DPAPI 边界由 tools/ai-production-dpapi.py 执行。使用合成密钥及临时目录，仅检查密文、非敏感状态和拒绝不安全地址。
- 原生验收使用来宾运行器的 ai-probe、ai-soak 或 ai-production。验收和生产分别使用收据所指的 Windows 目录和宿主哈希。Windows 用户会话独立运行，Mac 负责启动和收集。持续时间以同一运行 ID 的终态为准。
- 旧版 unittest 使用完整的已跟踪镜像和现有桌宠夹具。合成 Qt 图像走原有的 offscreen 和逻辑缩放 1。P7 原生 GUI 复用的基线单独列明。

运行契约见 [AI 服务协议](../../../AI_SERVICE_PROTOCOL.md)，阶段交付的构建哈希及覆盖率见 [验收报告](REPORT.md)。
