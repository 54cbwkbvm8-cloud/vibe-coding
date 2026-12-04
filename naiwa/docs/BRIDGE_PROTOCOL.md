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

## 6. 一次性握手令牌（P2a 已实现）

**传输**：Python 生成 32 字节（256 位）随机数，转为 64 位十六进制字符串，通过**标准输入**写入子进程；不出现在命令行或环境变量。桌宠以 `--bridge --bridge-token-stdin` 启动，启动时读取一行。

**已验证**：WinExe 的标准输入重定向可靠。`--token-probe` 在虚拟机里读入 13 个字符，输出 `OK 13`；Python 测试 `test_pet_token_stdin.py` 覆盖正常与空输入。

**规则**：

| 规则 | 实现 |
| --- | --- |
| 一次性 | 首次成功握手后令牌作废 |
| 10 秒过期 | 令牌创建后 10 秒内未使用即拒绝（`token_expired`） |
| 恒定时间比较 | 逐字节 XOR 累积，长度不同也走完整比较 |
| 重放 | 已使用后，只有**同一 PID** 可以重连；其他 PID 回 `token_consumed` |
| 缺失 | 需要令牌但 `hello` 没带 → `token_required` |
| 错误 | 不匹配 → `token_mismatch` |
| 日志 | 令牌不进日志，只记 `bridge_token_rejected <code>` |

**降低信任状态**：用户自己启动的桌宠没有令牌，只能靠 PID/路径/SID 核验，`hello_ack` 返回 `trusted=false`。该状态下禁用：

- `quit`（防止任意同用户进程关掉桌宠）；
- `pet.set` 中的 `autorun`（防止偷偷改开机自启）；
- P2b 的 `capture.hide` / `capture.restore`（防止恶意进程借截图流程隐藏桌宠）；
- 后续任何会改系统状态或读取屏幕内容的命令。

`ping`、`pet.query`、`settings.reload`、`state.set`、`event.subscribe` 仍允许。

## 7. P2a 命令与事件

命令：

| 名称 | payload | 说明 |
| --- | --- | --- |
| `state.set` | `{"state":"idle|thinking|listening|responding|error"}` | 未知状态回 `bad_state` |
| `pet.query` | — | 返回位置、尺寸、可见性、状态、饥饿、缩放、声音、音量、睡眠、贴边 |
| `pet.set` | `{"values":{...}}` | 支持 `scale/sound/volume/alpha/top/autorun`；ack 返回实际生效值 |
| `settings.reload` | — | 重新读取 settings.ini |
| `event.subscribe` | `{"events":["pet.clicked",...]}` | 只推送订阅的事件；`pet.error` 始终推送 |
| `bubble.show` | `{"blocks":[...],"theme":"light|dark"}` | 显示气泡；每次最多 200 块、文本 64 KiB |
| `bubble.append` | `{"blocks":[...]}` | 流式追加 |
| `bubble.stream` | `{"phase":"begin","theme":"light","animate":true}`、`{"phase":"delta","text":"…"}`、`{"phase":"end","outcome":"completed|cancelled|failed"}` | 独占当前快速回答的流式显示。开始时仅显示状态，后续纯文本增量不写日志，单次最多 8,192 个 UTF-16 单元。 |
| `bubble.theme` | `{"theme":"light"}` 或 `{"theme":"dark"}` | 更新已存在气泡的外观，保留正文、滚动位置和显隐状态 |
| `bubble.hide` | — | 隐藏气泡 |
| `pet.toggle_visibility` | — | 切换本次运行的手动显隐，与全屏和截图临时隐藏叠加 |
| `pet.open_menu` | — | 打开桌宠原有窗口菜单，适用于桌宠已手动隐藏时 |
| `capture.hide` | — | 隐藏桌宠、气泡、舞群，`DwmFlush` 后回 ack；每 2 秒最多一次 |
| `capture.restore` | — | 恢复隐藏前的可见性，不重播动画 |

### 命令权限表

| 命令 | 完整信任（有令牌） | 降低信任（用户自启动） |
| --- | --- | --- |
| `hello` / `ping` / `pet.query` / `settings.reload` / `event.subscribe` | 允许 | 允许 |
| `state.set` | 允许 | 允许（只影响外观） |
| `bubble.show` / `bubble.append` / `bubble.stream` / `bubble.theme` / `bubble.hide` | 允许 | 允许（只影响气泡显示） |
| `capture.hide` / `capture.restore` | 允许 | **允许**，每 2 秒最多一次（隐私保护：否则截图会拍到桌宠） |
| `pet.set` 的 `scale/sound/volume/alpha/top` | 允许 | 允许（非持久系统状态） |
| `pet.set` 的 `autorun` | 允许 | **拒绝** `command_forbidden`（会改开机自启） |
| `pet.toggle_visibility` / `pet.open_menu` | 允许 | **拒绝** `command_forbidden` |
| `quit` | 允许 | **拒绝** `command_forbidden`（任意同用户进程不应能关掉桌宠） |

`capture.hide` 的看门狗：10 秒没有 `capture.restore`、客户端断线或崩溃时，桌宠自行恢复并记录 `capture_watchdog` / `capture_restored_on_disconnect`。

`hello` 回执中的 `bubble_stream: true` 表明桌宠支持增量气泡。生成期间点击停止会发送无正文的 `bubble.event {"action":"stop"}`。旧桌宠使用 Qt 流式兜底，完成后仍可接收原有 `bubble.show`。

事件：`pet.clicked`、`pet.double_clicked`、`pet.drag_started`、`pet.drag_ended`、`pet.moved`（≤20Hz）、`pet.visibility`（reason: `fullscreen` / `edge` / `edge-exit` / `manual`）、`pet.fullscreen`、`pet.crowd`、`pet.hunger`、`pet.sleeping`、`pet.menu`、`pet.error`。事件只带坐标、尺寸、布尔值和菜单 id。

### 生产进程生命周期

- 主程序仅启动发行目录中的原生桌宠。处理连接时先核验本次子进程 PID 和当前用户 SID，再向该连接发送通过子进程标准输入共享的令牌。独立启动的桌宠保留按路径和 SID 核验的降级连接。
- 本次桌宠连接后持有系统通知区图标。右键发送 `pet.menu` 的 `tray` id，主程序仅在完全信任时打开共享主题菜单。发生断线时本次桌宠隐藏图标，主程序以自己的图标接管；桌宠窗口原有右键菜单与独立运行的托盘保留。
- 正常退出先发送完全信任的 `quit`，桌宠回执后在 WinForms 线程关闭。超时仅结束本次子进程。桌宠监视本次父进程退出，主程序异常丢失时自行退出；桌宠异常退出后主程序最多再启动一次。
- 截图先等待 `capture.hide` 成功回执才取帧，随后提交 `capture.restore`。若检测到桌宠但桥接不可用或回执失败，本次截图终止。桌宠的断线恢复和 10 秒看门狗仍生效。

### 测试钩子

| 参数/命令 | 说明 |
| --- | --- |
| `--capture-watchdog-ms N` | 覆盖看门狗超时，仅测试使用 |
| `--test-hooks` + `bubble.query` | 返回气泡纯文本，用于流式回归；未启用时 `unknown_command` |

测试钩子不写进 `protocol/samples/`，生产启动不传这些参数。

## 8. 兼容与演进

- 当前只接受 `v=1`；不匹配回 `version_mismatch` 并断开。
- 新增命令不需要升版本；新增必填字段需要升版本。
- 任何协议改动必须同时更新：C# 实现、Python 实现、`protocol/samples/`、两端测试。
