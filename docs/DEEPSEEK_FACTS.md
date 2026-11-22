# DeepSeek 官方信息核对

读取日期：**2026-11-22**
来源：<https://api-docs.deepseek.com/zh-cn/quick_start/pricing>
页面版本：**DeepSeek-V4.1-Flash-1017**（用户侧助手当天读取；搜索结果中的旧缓存页面价格/版本不同，以本页为准）

> **核对方式**：由用户侧助手读取官方页面并转述；Claude 在当前网络环境无法直接访问
> `api-docs.deepseek.com`（WebFetch 被策略阻断，WebSearch 无结果），因此本文件是
> **用户提供的事实记录**，不是 Claude 亲自核验的官方页面。

## 模型

| 项 | 内容 |
| --- | --- |
| 当前模型名 | `deepseek-flash` |
| 旧名/别名 | `deepseek-v4-flash`、`deepseek-v4-flash-vision-exp`，仍可调用，按 Flash 计费 |
| 上下文长度 | 1M tokens |
| 最大输出 | 384K tokens |
| 图像理解 | `deepseek-flash` 支持；`deepseek-v4-pro` 不支持 |
| 文件上传 | 官方页面未列出文件上传能力；继续在本机提取文本后放入提示词 |

## 价格（人民币 / 每百万 tokens）

| 模型 | 输入缓存命中 | 输入缓存未命中 | 输出 |
| --- | --- | --- | --- |
| `deepseek-flash` 空闲 | 0.02 | 1 | 4 |
| `deepseek-flash` 高峰 | 0.04 | 2 | 8 |
| `deepseek-v4-pro` 空闲 | — | 4.5 | 13.5 |
| `deepseek-v4-pro` 高峰 | — | 9 | 27 |

高峰时段（北京时间，周一至周五，不含法定节假日）：

- 09:00–12:00
- 14:00–18:00

其余时间与法定节假日全天为空闲时段，价格是高峰的一半。官方页面注明价格可能变动。

## 在本项目中的使用

- 价格表放在 `app/src/ai_quiz_overlay/data/deepseek_pricing.json`，含来源、读取日期、
  币种、单位与峰谷时段；代码只读取，不写死价格。更新价格只需改这个 JSON 并重跑测试。
- 附件费用只估算**输入**（按缓存未命中，保守），不估算输出；显示
  “输入约 ¥Y（估算）”，并注明“估算，以官方为准”。
- 法定节假日无法自动判断：按工作日峰谷计算，并保留“估算”标注。若以后接入节假日
  表，可在 `is_peak(..., holiday=...)` 传入。
- 请求显式设置 `"thinking": {"type": "disabled"}`（官方默认是思考模式），避免费用和
  延迟意外增加；`test_chat_provider.py` 锁定该字段。