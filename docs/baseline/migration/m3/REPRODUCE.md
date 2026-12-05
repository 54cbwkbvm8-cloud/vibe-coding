# M3 验收入口

在 `desktop/naiwa` 执行 `npm ci`、`npm run check`、`npm run lint`、`npm test`、`npm run build`。Chrome 脚本接收浏览器 EXE 和证据输出目录。默认执行交互及性能采样，`--settings-matrix` 记录浅深主题和宽窄窗口的全部设置分类，`--motion-preview` 记录浏览器实际动画帧。渲染数据为合成内容。

Windows 构建使用 `desktop/naiwa/tools/build-m3.ps1`。传入用户工作区和当前仓库的路径并指定 `production` 或 `acceptance`，两者使用隔离的 M2 正式或本地 HTTP Python 冻结组件。验收模式额外打开 Vite 组件页。正式 ZIP 由 `package-m1.py --phase M3` 构建，随后用 `verify-m3-package.ps1` 在 Windows 中文目录校验载荷。

来宾运行器继续以随机 ID 串行运行。使用 `tools/vm/guest_acceptance_mac.sh` 启动 `m3-production`、`m3-probe`、`m3-visual` 或 `m3-soak` 并读取镜像状态。对已派发的 ID 查询原运行。桌宠 Rust 测试和 GUI 场景使用同一桌宠运行边界，应当串行，防止测试实例相互干扰。

M3 的生产版验收不录入实际密钥；独立验收版走 Python 正式 Provider 的本地 HTTP 分片服务。图片只截取拥有的合成应用窗口。原生系统 DPI 由 Windows 查询，浏览器 DPR 单独登记。
