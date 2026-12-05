# M2 AI 依赖与复用

## 本阶段开工时的依赖图

```mermaid
flowchart LR
  Q[原版 Qt 界面] --> W[ProviderChatWorker]
  W --> X[ProviderExecution]
  R[新版 React] --> T[Tauri 命令和 Rust Job]
  T --> S[Python v2 标准流适配]
  S --> X
  S --> D[Python 配置只读适配和 Windows DPAPI]
  X --> C[ChatProvider 接口]
  C --> H[DeepSeekApiProvider 和 httpx]
  H --> N[官方 HTTPS 或隔离验收 HTTP]
```

| 模块 | 原有依赖 | M2 处理 |
| --- | --- | --- |
| `chat_provider.py`、`provider_registry.py` | 配置和接口，无 Qt | 直接复用，保持 Provider 工厂 |
| `deepseek_provider.py`、`deepseek_errors.py` | httpx、响应映射、元数据日志 | 复用网络客户端及官方端点，补 SSE 边界和终态 |
| `provider_worker.py`、`deepseek_worker.py` | QObject、信号与旧入口 | 原签名保留，业务交给 `ProviderExecution` |
| `main_window.py`、`assistant_controller.py` | QThread 及窗口生命周期 | 原入口保留。兼容层继续发分片、完成、失败、取消四类信号 |
| `chat_session.py`、`persona.py` | Python 会话数据，纯业务 | 复用系统提示、人设约束和解题结构检测。新版会话仅内存 |
| `config.py`、`credentials.py` | JSON、Windows DPAPI | 共用解析验证。新版健康只查询密钥是否存在。读取旧文件时不写迁移结果 |
| 识图模型能力 | Provider 能力标志和 `vision_support.py` | 保留能力查询和原 Qt 请求。新版区域截图、附件和语音入口后续迁移 |

旧版可兼容的配置在新版中仍然可读。新服务不执行文件迁移，旧文件中的未知字段、原格式和版本号保持原样，非法配置不会导致自动覆盖。新版会话管理和磁盘存储计划留在 M4。截图及系统视觉入口留在 M5/M6。测试重点分别在 Python 的 Provider/执行/协议契约、Rust 端帧/进程状态和 React 会话隔离。

在新增提供商前，沿用 `ChatProvider`、`ChatRequest`、`ChatStream` 和 `ProviderCapabilities`。需要提供独立的 endpoint 校验、凭据目标策略、取消支持与错误枚举映射。公开设置仍只能绕经窄权限命令调用；新提供商不能借当前 DeepSeek 密钥读取路径向其他源发送凭据。

2026-12-04 对照官方 Chat Completions 和 Error Codes 核对 SSE、结束标记、思考开关及状态码。未执行线上付费请求，也没有覆盖现有模型。旧版视觉能力继续以原先已验证模型名单和所选模型为准。
[Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) · [Error Codes](https://api-docs.deepseek.com/quick_start/error_codes/)
