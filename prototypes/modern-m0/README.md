# 奶蛙的荣光 M0 原型

合成聊天与设置原型位于此目录。前端复用旧版颜色令牌和品牌头像，由 Vite 构建。

```text
npm ci --ignore-scripts
npm run build
```

浏览器验收使用本地静态服务器和 `tools/browser-smoke.mjs`。Windows 实际浏览器截图使用 `tools/windows_browser.py`。`tools/test_sidecar_fixture.py` 验证独立 Python 流样件。`tools/windows_baseline.py` 只用于从已验证的旧版提取基线数据，传入清洁解压路径；该脚本会启动并仅清理自己的实例。

`src-tauri` 是以 Windows 为目标的最小壳。Cargo 工具链齐备后，首次生成并版本控制 Cargo.lock，再验证 `npm run tauri -- build --target x86_64-pc-windows-msvc --no-bundle`，随后记录 PE 与 Windows 用户会话结果。当前工具链阻塞、实际验收和测试证据见 [M0 报告](../../docs/baseline/migration/m0/REPORT.md)。

头像取自 `app/assets/brand/logo@2x.png`；沿用该目录的版权说明。原型请求和回答全部为合成内容。
