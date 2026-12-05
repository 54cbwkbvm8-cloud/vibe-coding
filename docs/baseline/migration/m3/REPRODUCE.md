# M3 验收入口

在 `desktop/naiwa` 执行 `npm ci`、`npm run check`、`npm run lint`、`npm test`、`npm run build`。Chrome 脚本接收浏览器 EXE 和证据输出目录。默认执行交互及性能采样，`--settings-matrix` 记录浅深主题和宽窄窗口的全部设置分类，`--motion-preview` 记录浏览器实际动画帧。渲染数据为合成内容。

Windows 构建使用 `desktop/naiwa/tools/build-m3.ps1`。传入用户工作区和当前仓库的路径并指定 `production` 或 `acceptance`，两者使用隔离的 M2 正式或本地 HTTP Python 冻结组件。验收模式额外打开 Vite 组件页。第三种模式 `soak` 使用隔离源代码副本及固定的 WebView2 测试驱动，同时重冻只允许本地回环的 Python 夹具。正式 ZIP 由 `package-m1.py --phase M3` 构建，随后用 `verify-m3-package.ps1` 在 Windows 中文目录校验载荷。

来宾运行器继续以随机 ID 串行运行。使用 `tools/vm/guest_acceptance_mac.sh` 启动 `m3-production`、`m3-probe`、`m3-visual`、`m3-windows`、`m3-focus-preview` 或 `m3-dom-soak` 并读取镜像状态。对已派发的 ID 查询原运行。桌宠 Rust 测试和 GUI 场景使用同一桌宠运行边界，应当串行，防止测试实例相互干扰。

M3 的生产版验收不录入实际密钥；独立验收版走 Python 正式 Provider 的本地 HTTP 分片服务。图片只截取拥有的合成应用窗口。原生系统 DPI 由 Windows 查询，浏览器 DPR 单独登记。


`m3-dom-soak` 的 Python 运行器先验证可交互窗口，然后只触发一次固定的本地测试选项。后续由原生 WebView2 驱动点按现有控件，使用与正常输入共用的 React 草稿状态填入合成文本，真实 React、Tauri、Rust、Python 正式 Provider 逐层运行。Python 运行器另行核对本地 HTTP 请求数目、顺序、流标志和会话隔离，保留真实工作集、CPU、句柄、线程及退出进程数据。退出必须看到 WebView2 的完成状态，达到 1,800 秒且不少于 30 轮。`m3-windows` 在生产宿主运行 20 轮实体按键、指针及托盘操作，并执行 3 组固定种子窗口组合。`m3-focus-preview` 单独验证被动唤出、其他窗口保持焦点、显式输入激活、截图和托盘退出。

生产包没有测试驱动、模型标记、远程调试或新增权限。回环入口拒绝不匹配的地址和端口。试次编号、证据和 SHA-256 见同目录验收报告。
