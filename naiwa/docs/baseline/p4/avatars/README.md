# 自定义头像（我的 / 奶蛙）与默认头像

渲染：`tools/vm/run_avatars.py`，Windows 11 虚拟机离屏，生产 `Avatar` 控件；
`1x/2x/3x` 分别对应 100% / 200% / 300% 缩放，`light/dark` 为两种主题。

## 1. 对比图

| 文件 | 内容 |
| --- | --- |
| `avatars-1x-{light,dark}.png` | 默认我的 / 自定义我的 / 默认奶蛙 / 自定义奶蛙，28、36 px |
| `avatars-2x-…` | 同内容，200% 缩放 |
| `avatars-3x-…` | 同内容，300% 缩放 |
| `settings-avatars-{light,dark}.png` | 设置 → 个性化 → 头像：两个槽位、预览、选择/恢复默认 |

自定义素材是**测试生成**的纯色图形，不含任何个人照片；渲染前用生产
`PersonalizationAssetDraft.stage_avatar()` 生成，带圆形遮罩并去除元数据。

## 2. 实现

- 新槽位 `personalization.user_avatar_asset` / `naiwa_avatar_asset`，写入
  `config.json → personalization.avatars = {user, naiwa}`；资源 ID 仍走
  `_validate_asset_id`，只允许安全字符。
- 选择图片复用现有裁剪对话框与 `load_local_image()`（20 MiB、8192 边、
  2400 万像素、格式白名单、拒绝动图）；`stage_avatar()` 输出 1024×1024
  ARGB PNG，先用圆形路径裁剪，再原子写入临时目录，保存时才提交。
- 默认：我的头像为线性人物图标（不写盘）；奶蛙头像为标题栏 logo
  （跟随个性化 logo）。自定义后，消息、状态卡使用自定义图；空状态大 logo
  仍跟随标题 logo。
- 显示尺寸：消息与状态卡 28 px，对比图另示 36 px；`load_avatar_icon()`
  生成 1x/2x/3x 三档，非方图按中心方裁再缩放；`Avatar` 自身 `WA_Translucent`
  + 圆形裁剪，没有方角或黑色描边。
- 保存/取消：头像预览走同一条 `personalization_preview` 通道；取消恢复
  已保存值，保存后旧资源按 `current_asset_ids()` 清理。

## 3. 测试（7 项，`app/tests/test_avatars.py`）

- 圆形遮罩、1024 主图、元数据已清除、两个 ID 不冲突；
- 运行时正确解析已提交/缺失的头像资源；
- `QIcon` 含 28/56/84 三档（1x/2x/3x）；
- 默认我的返回 `None`（保留线性图标），默认奶蛙返回标题 logo；
- 主窗口状态卡与消息气泡使用自定义头像；
- `Avatar` 组件四角透明、中心不透明。

## 4. 限制

- 对比图是纯色测试图形；真实照片的取景由裁剪对话框决定。
- 未覆盖系统缩放 150%/250% 等非整数倍；1x/2x/3x 已覆盖。
- 头像只影响 Qt 主程序；C# 桌宠形象仍由 `ball_image_asset` 控制。