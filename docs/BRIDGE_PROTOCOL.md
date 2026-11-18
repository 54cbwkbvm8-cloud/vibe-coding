# 桥接协议 v1

实现位置：

- C#：`pet-src/源码/NaiwaDesktop/BridgeProtocol.cs`、`BridgeServer.cs`
- Python：`app/src/ai_quiz_overlay/services/pet_bridge/`
- 共享样例：`protocol/samples/`（两端测试都读取同一份）

## 1. 传输

- 命名管道：`\\.\pipe\NaiwaGlory.PetBridge.v1.<SID 哈希前 8 位十六进制>`
- 字节模式；4 字节**无符号大端**长度前缀 + UTF-8 JSON。
- 单帧上限 1 MiB；0 长度、超限、截断都拒绝。
- 服务端 `maxNumberOfServerInstances = 1`；创建失败返回 `pipe_unavailable`，不回退到其他名字。

## 2. ACL

| 主体 | 权限 |
| --- | --- |
| 当前用户 SID | 完全控制 |
| SYSTEM | 只读 |
| Network（`S-1-5-2`） | 显式拒绝 |

## 3. 消息

```json
{"v":1,"id":12,"kind":"cmd","name":"hello","payload":{}}
{"v":1,"id":12,"kind":"ack","name":"hello","ok":true,"payload":{}}
{"v":1,"id":12,"kind":"err","code":"unknown_command","payload":{}}
{"v":1,"kind":"evt","name":"pet.ready","payload":{}}
```

规则：

- 顶层只允许 `v`、`id`、`kind`、`name`、`ok`、`code`、`payload`。
- `v` 必须是整数 1。
- `cmd` / `evt` 必须有非空 `name`（≤ 64 字符）；`err` 只需要 `code`。
- `id` 为 1..2^32-1；`err` 允许 0 表示「协议级错误，无法对应请求」。
- `payload` 必须是对象。
- 深度 ≤ 8；单个字符串 ≤ 64 KiB；对象/数组 ≤ 256 项；整数必须在 int64 内。
- 重复键、非法 UTF-8、`NaN` / `Infinity` 一律拒绝。

## 4. 握手与心跳

1. 客户端连接后必须首先发送 `hello`，`payload.protocol = 1`。
2. 服务端回复 `hello_ack`（`ack` + `name=hello`），携带 `protocol`、`pet`、`bridge`。
3. 之后的命令才被接受；否则回 `hello_required` 并断开。
4. 客户端每 5 秒发 `ping`；服务端回 `ack`。
5. 每帧读取总截止 10 秒；超时断开（`truncated_frame` / 连接关闭）。

## 5. 限流与重复 id

- 令牌桶：100 条/秒，突发 200；超限回 `rate_limited` 并断开。
- 最近 256 个 id 去重；重复回 `duplicate_id` 并断开。

## 6. 一次性握手令牌：评估与建议

**方案**：Python 启动桌宠时生成 32 字节随机数，通过继承句柄（或 stdin）传给子进程，不放在命令行；`hello` 里带上令牌，桌宠比对。

| 优点 | 缺点 |
| --- | --- |
| 同用户下其他进程即使知道管道名，也无法完成握手 | 需要改 `CreateProcess` 调用，增加句柄继承与生命周期管理 |
| 不依赖 PID / 路径，能抵抗「先启动同名管道」的竞态 | 桌宠独立启动时没有令牌，仍需 PID/路径核验 |
| 实现量小（约 60 行 C# + 30 行 Python） | 若令牌被同用户进程通过调试器/内存读取，仍然失效 |

**建议**：值得做，放在 P2 与命令扩展一起做；P1 不实现，先靠 PID + 路径 + SID 核验。理由：

- P1 只开放 `hello` / `ping` / `quit`，同用户恶意客户端的收益很低；
- P2 会开放气泡、状态、截图隐藏、显示/隐藏等命令，届时令牌的价值明显上升；
- 令牌不能替代 PID/SID 核验，只能叠加。

## 7. 兼容与演进

- 当前只接受 `v=1`；不匹配回 `version_mismatch` 并断开。
- 新增命令不需要升版本；新增必填字段需要升版本。
- 任何协议改动必须同时更新：C# 实现、Python 实现、`protocol/samples/`、两端测试。