# Python AI 服务协议 v2

## 传输和生命周期

Rust 仅启动与自身同目录下的 `sidecars/python/naiwa-ai.exe`，通过继承的匿名标准流往返。套件和生产包都使用同一个执行核心。生产入口只读验证旧版 DeepSeek 配置。验收入口编入独立冻结文件，只接受测试进程提供的 `http://127.0.0.1:<port>`。服务不监听本地端口。所有线上数据请求只由 Python Provider 发出。

每条消息由 4 字节无符号大端长度和对应的 UTF-8 JSON 对象组成。帧正文 1 至 262,144 字节。Python 拒绝重复对象字段、无效 UTF-8、单独代理码点、非有限数及超过 8 层的结构。Rust 在分配前检查长度，拒绝未知字段和非法枚举。stdout 只承载协议。日志沿用仅记录事件类型和 HTTP 状态的日志渠道。

Rust 按需启动一条受 Windows Job 管理的子进程。每次只允许一项操作，完整请求结束后回收 Python。健康检查、保存凭据与聊天共享互斥。程序退出先停止接收业务，再取消现有工作，关闭 Job 时只清理本应用启动的进程。传输断开或崩溃不会自动重送用户消息，下一次发送启动新进程。

## 客户端命令

在子进程写出 `{"v":2,"kind":"hello"}` 后，主机发送一个带 `v`、`kind`、`id` 的对象。每个字段按下表提供。可省字段等价关系仅出现在返回结构，输入缺项或多项均拒绝。

| kind | 附加字段 | 结果 |
| --- | --- | --- |
| `health`、`config`、`capabilities` | 无 | `ready` 带 `data` |
| `start` | `session`、`text`、`history` | `accepted`，零或多条 `chunk`，一个终态 |
| `cancel` | `session` | 作为活动 `start` 的第二条帧，使用同一 `id` 和 `session` |
| `shutdown` | 无或活动请求的 `session` | 空闲时 `closed`。有活动时停止请求并退出 |
| `save_key` | `key` | `saved`。仅生产入口启用，ASCII 可打印无空格，上限 512 字节 |

`id` 和 `session` 是范围 [1, 2³²−1] 的整数。Rust 拒绝当前应用进程内重放的聊天请求编号。React 每次新建对话递增会话编号。上下文仅收录相同对话中已完整结束的问答，并以最新整轮优先。文本按 UTF-8 计最多 2,000 字节。历史最多 16 轮、48 KiB，每条只接受 `role` 和 `content`，角色按 user、assistant 循环。系统提示词和人设由 Python 使用旧版配置构造。协议 v2 当前只接受文本。

## 响应和终态

| kind | 附加字段 |
| --- | --- |
| `ready` | `id` 和 `data`。数据仅包含 credential、model、mode、streaming、images、timeout_seconds |
| `accepted` | `id` 和 `session` |
| `chunk` | `id`、`session`、从 0 开始密集递增的 `seq`、最多 2,048 字节非空 `text` |
| `completed`、`cancelled` | `id` 和 `session` |
| `failed`、`timed_out` | `id`、`session`、受限枚举 `code` |
| `rejected` | `id` 和 `code` |
| `saved`、`closed` | `id` |

认证、权限、余额、无效请求、模型、限流、网络、DNS、TLS、服务端、解析、响应大小和本地配置错误使用协议错误码。异常信息和提供商响应正文不经错误通道传输。SSE 读取要求有效 UTF-8 和 `[DONE]`，空流报告 `invalid_response`。使用量目前可在 Provider 层识别并跳过，协议 v2 未向前端提供用量统计。

互斥状态是空闲、活动、关闭。每个已接受请求最多一个终态。Rust 校验每条分片编号和会话，终态到达即停止按普通分片读取。React 按请求、会话和顺序过滤，不能将部分失败或已取消回答加入后续上下文。整条回答不超过 512 KiB，Rust 最多接受 16,384 个分片。Python 同步写入继承管道，Rust 顺序处理，无提前排队或并发请求。

握手与请求写入上限 8 秒，HTTP 连接时限不超过 10 秒，读取时限沿用有效配置。宿主总体上限 300 秒。取消后最多等待 800 毫秒给 Python 释放连接并发送终态，超期只结束此请求的 Job 子进程。DNS 和等待响应头时底层同步调用可能无法立即响应 Python 的关闭请求，宿主兜底提供最终资源回收。前端停止展示分片后等 Rust 回收才恢复可发送状态。潜在一轮的早到取消会按请求和会话匹配。

已知版本不兼容返回 `bad_version`。截断或无法准确关联请求的帧导致关闭。协议异常、端点退出、应用崩溃不触发自动重试。

## M4 的兼容扩展

协议头和 256 KiB 帧限制保持不变。增加 `settings_get`、`settings_update`、`settings_reset`、`delete_key`、`test_connection` 和 `preview_attachment`。设置操作校验官方来源与版本，成功后返回有类型的设置或操作确认。连接测试发送固定的合成问题，限制输出 1 token。窗口只读取密钥是否配置。

`preview_attachment` 只接受 Rust 已持有的系统文件选择结果。它返回解析状态、长度、估算费用、最多 1,000 字符的纯文本预览和内部内容签名。用户确认后，`start` 可携带最多五条路径和内容签名。Rust 侧凭选择编号和确认范围取出路径。Python 在调用 Provider 前重新隔离解析，签名不一致时返回 `attachment_changed` 并阻止网络请求。附件正文通过原有引用边界传给 Provider，路径仅在继承的进程管道内传输。

M4.1 的历史清除是 Rust 既有 `chat_history` 能力内的固定动作。附件重试也在 Rust 选择状态内排队，随后继续使用现有预览协议，Python 帧和终态保持不变。
