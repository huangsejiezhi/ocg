# ocgmonitor — OpenCode Go 用量仪表盘

<p align="center">
  <img src="assets/ocgmonitor.ico" width="64" alt="ocgmonitor">
</p>

<p align="center">
  <b>本地优先的 OpenCode Go 用量统计面板</b>：配额窗口、Token 构成、模型排行、使用记录，打开即见。
</p>

<p align="center">
  <a href="./README_en.md">🌐 English</a>
</p>

---

## ✨ 功能

- **配额窗口实时监控**：滚动 5 小时 / 每周 / 每月，进度条 + 剩余比例 + 重置倒计时
- **用量概览**：缓存命中率 / 命中量 / 总 TOKEN（含缓存命中）/ 请求数 / 费用 / 会话数
- **今日趋势**：24 小时输入 / 输出柱状图
- **用量统计**：Token 构成（输入 / 输出 / 推理 / 缓存读 / 缓存写 / 会话）、模型用量环形图 + 排行、费用/请求/总 TOKEN 趋势
- **会话历史**：按会话聚合请求数 / 输入 / 输出 / 推理 / 总 Token / 成本，分页浏览
- **使用记录**：请求级明细分页浏览，支持模型筛选、搜索与排序
- **内置 WebView 登录**：独立登录窗口打开官方授权页，自动回填 cookie 与工作区，无需手动复制
- **自动同步**：增量同步（1/5/15/30 分钟可选）+ 同步范围设置（30/60/90/180 天 / 所有）
- **双主题**：亮色 / 深色一键切换；中英双语界面
- **隐私模式**：默认开启，隐藏工作区、会话、路径和精确时间等敏感信息
- **系统托盘**：关闭窗口最小化到托盘；使用中性极简图标
- **本地优先**：所有数据保存在本机 SQLite，登录凭据仅用于同步官方接口

## 🖥 快速开始

### 直接使用（Windows）

下载 [Releases](../../releases) 中的 `ocgmonitor.exe`（单文件，无需安装）：

1. 双击运行，欢迎页点击「立即登录」弹出官方授权窗口
2. 完成登录后自动进入面板并同步用量数据
3. 数据保存在 exe 同目录 `data\` 文件夹

> 需要 Windows 10/11（自带 WebView2 Runtime）。关闭窗口会最小化到系统托盘。

### 源码运行

```bash
pip install -r requirements.txt
python entry.py
```

### 打包

```bash
build.bat
```

输出 `dist\ocgmonitor.exe`（--noconsole 无黑窗，含中性图标与托盘支持）。

## 🔒 数据目录

- 数据库文件名为 `ocgmonitor.db`，位于数据目录（源码运行默认 `<项目>/data`，打包版默认 exe 同目录 `data/`）。
- 环境变量 `OCGMONITOR_DATA` 可覆盖数据目录位置。
- 浏览器本地设置使用 `ocgmonitor-*` 键。
- 日志文件名为 `ocgmonitor.log`（另有登录/主流程诊断日志）。
- 配置模板见 [.env.example](.env.example)。

## 🌐 网络与凭据安全

- 请求默认遵循 `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`；在设置接口中可显式配置 `proxy_enabled` 与 `proxy_url`（例如 `http://127.0.0.1:7890`），也可将 `proxy_enabled` 设为 `false` 强制直连。
- Windows 版本使用当前用户绑定的 DPAPI 保护登录凭据；旧数据库中的明文 token 会在首次成功读取时自动迁移，不会强制退出登录。
- 日志写入系统临时目录并自动脱敏 token、Cookie、Authorization 和本地服务会话参数。

## 📊 数据说明

- **数据来源**：opencode.ai 工作区用量接口（`/_server` server-fn）+ 配额页 HTML 解析
- **总 TOKEN** = 输入（含缓存命中）+ 输出 + 推理
- **缓存命中率** = 命中 /（命中 + 未命中）
- **费用**：USD 原始值，人民币按 open.er-api.com 实时汇率换算（24h 缓存）

> 用量接口依赖 OpenCode 网站的内部 `server-fn` 响应格式。程序会在状态码、响应 Schema 或分页游标异常时停止当前操作并保留历史数据；OpenCode 网站升级后仍可能需要更新解析器。

## 🔒 隐私

- 登录 cookie 仅保存在本机，绝不写入日志、绝不上传
- 用量数据全部本地存储，应用不含任何遥测

## 🛠 技术栈

Python · pywebview (WebView2) · SQLite · Chart.js · pystray

## 📬 项目地址

- GitHub：[huangsejiezhi/ocg](https://github.com/huangsejiezhi/ocg)
- 自动更新：当前仍安全禁用；发布正式版本后再启用。

## 📄 License

[MIT](LICENSE) © ocgmonitor
