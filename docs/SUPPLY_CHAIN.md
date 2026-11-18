# 供应链与信任模型

本文件说明融合项目从哪里获取工具与依赖、校验什么、以及**哪些环节没有被验证**。

## 1. 工具链（只装一次）

| 工具 | 官方来源 | 校验 | 存放 |
| --- | --- | --- | --- |
| PortableGit 2.56.1 | `github.com/git-for-windows/git` Release | SHA-256（来自 Release 说明）+ Authenticode 签名 | `%USERPROFILE%\tools\PortableGit` |
| .NET SDK 8.0.428 | `builds.dotnet.microsoft.com` | SHA-512（来自 `release-metadata/8.0/releases.json`） | `%USERPROFILE%\.dotnet` |
| .NET SDK 10.0.404 | 同上 | SHA-512（来自 `release-metadata/10.0/releases.json`） | 同上 |
| Python 3.11.9 x64 | `python.org` | MD5（发布页）+ Authenticode 签名（Python Software Foundation） | `%LOCALAPPDATA%\Programs\Python\Python311` |

安装包先下载到主机的 `vendor/tools/`，再通过共享目录传入虚拟机；**虚拟机内会重新计算哈希**，不信任共享目录的传输过程。

## 2. Python 依赖

- 版本以 `app/requirements.lock` 为准。
- 每个轮子的 SHA-256 取自 **PyPI 官方 JSON API**（`https://pypi.org/pypi/<name>/<version>/json`）。
- 文件优先从 `files.pythonhosted.org` 下载；该 CDN 在当前网络下只有约 200 KB/s，超时后改用清华镜像。
- **镜像只提供字节，不提供可信度**：镜像文件必须与 PyPI 官方 JSON 里的 SHA-256 完全一致，否则拒绝。
- 生成 `requirements-hashes.txt` 后，安装使用：

```powershell
python -m pip install --require-hashes --no-index --find-links vendor/wheels -r requirements-hashes.txt
```

`--require-hashes` 会拒绝任何未在锁文件中列出的传递依赖，也会拒绝哈希不匹配的文件。

## 3. 构建期依赖

- PyInstaller 等构建依赖版本见 `app/requirements-build.txt`，尚未生成哈希锁；P7 打包阶段补齐。
- .NET 的 `Microsoft.NETFramework.ReferenceAssemblies` 由 NuGet 还原。当前未启用 `packages.lock.json`，P7 会补上并改为 locked mode。

## 4. 运行时数据

- 语音模型：只在用户点击下载后，从固定白名单来源获取，校验固定 SHA-256（沿用项目 A 的规则）。
- 官网浏览器组件：只接受本机构建或用户手动导入的 ZIP，校验清单、逐文件 SHA-256 和版本。

## 5. 防得住什么

- 官方 CDN 或镜像被替换文件：哈希不匹配，安装中止。
- 共享目录在传输中被替换：虚拟机内再次校验哈希。
- 依赖解析被上游偷偷升级：版本与哈希都固定，`--require-hashes` 拒绝未列出的包。
- 工具安装包被替换：SHA-256 与 Authenticode 双重校验。

## 6. 防不住什么（如实说明）

- **主机本身已被攻破**：攻击者可以在下载后、校验前替换文件，也可以改校验脚本。本项目不提供主机完整性保证。
- **PyPI 官方元数据被攻破**：哈希取自 PyPI，如果 PyPI 本身被篡改，校验无法发现。
- **镜像的 TLS 被中间人替换**：镜像只提供字节，但中间人可以返回与官方哈希不符的文件——会被拒绝；若同时篡改 PyPI 元数据，则超出本模型。
- **你已有的 Python 3.11.9 安装**：本次只验证了官方安装包，没有重装或校验现有安装的文件完整性。
- **NuGet 还原**：当前没有哈希锁，P7 之前不能声称 NuGet 依赖已固定。
- **构建产物**：PyInstaller 与 .NET 编译结果没有可复现构建保证；两次构建的二进制不保证逐字节一致。