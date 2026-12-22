# 科研仪器电子设计 · instrument-electronics

用于科研仪器的元件选型、电路审查、采样固件、嘉立创 EDA 和样机验证。主 Skill 负责整合证据并独立判断。五个配套 Skill 各自安装，按任务调用。

## Windows 换机

1. 从私有仓库的 **Code → Download ZIP** 下载，或取用已经保存的离线换机包。右键 **全部解压** 到本地短路径。不要直接在压缩包内运行。
2. 打开含有 `SKILL.md` 的文件夹，双击 **`install.cmd`**。等待窗口显示新装和保留数量。在线版下载公开依赖，离线包自动读取自带的资源。正常安装无需 Git、GitHub CLI、npm 或管理员权限。
3. 完全退出再打开 Codex。在新对话中输入 **请用 $instrument-electronics 检查两颗 LT3092 驱动一颗 LED 的可行性，先不修改工程**。需要核验文件时在解压目录打开终端运行 `.\install.cmd -Check`。

安装器需要 Python 3.10 或更新版本，优先查找 Codex 自带运行环境，再查找已安装的 Python。若提示未找到，先启动一次 Codex，仍缺少时安装 [Python for Windows](https://www.python.org/downloads/windows/) 并勾选添加到 PATH。离线包包含六个 Skill 及专用依赖，运行环境和客户端需要另备。

**安装到哪里？** 指定 `CODEX_HOME` 时使用它的 `skills` 子目录。未指定时，已有本套 Skill 的 `%USERPROFILE%\.codex\skills` 沿用原目录。全新环境默认使用 [Codex 用户级目录](https://developers.openai.com/codex/skills/) `%USERPROFILE%\.agents\skills`。两个目录中的已有同名项都会受到保护。`-SkillsDir` 可明确指定自己的目标目录，安装器将只检查该目录。

**已有文件怎么办？** 已存在且入口与关键文件完整的目录会保留，缺项或同名冲突会停止并提示位置。不会替换本地修改、复制登录信息、安装系统服务、启动 Bridge 或更改客户端设置。升级前先备份并把旧目录移到技能搜索路径之外，再运行安装。正在用 Git 管理主 Skill 时，在该仓库用 Git 更新，保留 `.git`。

## 六个 Skill 各自做什么

| Skill | 用途与来源 | 换机版本 |
|---|---|---|
| [instrument-electronics](SKILL.md) | 围绕需求、手册证据、反向审查和实测组织设计 | 本仓库 |
| [design-and-review-circuit](https://github.com/Keitark/pcba-design-skills/tree/d41e9996f052016727403236cf0f7476f8f23a1b/.agents/skills/design-and-review-circuit) | 原理图、元件和电路审查 | d41e999 |
| [lcsc](https://github.com/aklofas/kicad-happy/tree/6b9767e19979cdef91631573753b1547efdbeab9/skills/lcsc) | 按型号、料号和参数初筛，查找资料 | 6b9767e |
| [lcsc-agent](https://agent.szlcsc.com/skills/lcsc-agent.zip) | 立创商城官方采购助手，核库存、阶梯价和可采购性 | 1.1.12 |
| [easyeda-api](https://github.com/easyeda/easyeda-api-skill/tree/0df838b5790890a9f69b3c1480f15d7a2c904b7e) | 嘉立创 EDA 专业版 API、WebSocket Bridge | 1.1.102，附 ws 8.21.3 |
| [embedded-systems](https://github.com/Jeffallan/claude-skills/tree/2a775921812cc1621a104c29adc2a72d0d243b9d/plugin/skills/embedded-systems) | MCU、ADC、定时器、通信、低功耗和固件时序 | 1.1.0 |

### 第一次联网使用

- **立创商城**　新版官方包采用 OAuth。使用客户端提供的立创商城连接器完成登录授权。支持远程 MCP 的客户端可按其说明连接 `https://agent.szlcsc.com/mcp`。以能只读查询指定商品为验收标准。不要把密钥、令牌、浏览器会话或平台配置写进本仓库。已有旧版会原样保留。
- **嘉立创 EDA**　需要 [Node.js 18+](https://nodejs.org/)、嘉立创 EDA 专业版桌面端和启用的 Run API Gateway。使用时按 `easyeda-api/SKILL.md` 连接，先读当前工程、分支和图页，确认无误后再执行授权的修改。若安装器找到的是 Codex 内置 Node，可用 `-Check` 显示的路径运行。安装成功不代表已经连接到编辑器。
- **项目上下文**　把工程、项目的 `AGENTS.md` 和硬件协作记录单独备份。新项目没有旧记录时可直接说明目标和约束。不要把模板算例当成已确定的器件规格或样机实测。

## 常用命令

在解压后的根目录中打开 PowerShell。以下命令分别用于检查、试装、强制离线以及制作新的离线换机包。文件名和目录可以自行修改。

```powershell
.\install.cmd -Check
.\install.cmd -SkillsDir "$env:TEMP\instrument-demo\skills"
.\install.cmd -Offline
.\install.cmd -BuildOffline "$HOME\instrument-electronics-offline.zip"
```

- `-Check` 只读检查六个入口和关键文件，并检测 Node.js，退出码 0 表示通过，2 表示缺少环境或技能，1 表示文件冲突或错误。不会发起商城查询或连接 EDA。
- `-BuildOffline` 从锁定的公开来源构建，或复用已验证的缓存。仅收集安装器明确列出的主 Skill 文件和五套配套文件，不打包用户技能目录、项目、凭据或 Git 历史。目标 ZIP 必须尚不存在。请把该包单独保存在自己的备份位置，遵守各上游许可和服务条款。
- `-CacheDir` 可指定包含 `companions.zip` 或清单所列原始压缩包的目录。离线包默认缓存位于 `dependencies/cache/`。重复运行优先保留已有项。全套已安装时不会重新下载。
- 若提示校验失败，先用之前保存的离线包。官方商城下载地址可能更新。维护时应检查来源和文件差异，复核版本与摘要，重新试装后再发布。勿关闭校验。

## 设计与维护

[主流程](SKILL.md)按需指向 2 份核查参考、5 篇设计笔记和 3 个可另存的模板。简单问答直接解释原理，选型与正式交付按风险展开，不强制每次生成表格。保留原厂证据、工程推算、仿真、设计检查和台架实测之间的界限。

[版本清单](dependencies/skills.json)记录来源、提交或版本、压缩包 SHA-256 和安装文件集合摘要。[lcsc 文件清单](dependencies/lcsc-files.json)列出需要的公共模块。安装器只调整其 `_core_path.py` 的依赖位置，并按 EasyEDA 自带锁文件校验 ws 的 SHA-512。安装过程不会执行第三方安装脚本。详见[变更记录](CHANGELOG.md)。

本机编辑后需要显式提交和推送才会更新 GitHub。下载 ZIP 安装的副本和旧离线包不会跟随仓库自动更新。添加主 Skill 文件时，记得同步维护 `dependencies/install.py` 中的 `MAIN_FILES`，并在空目录验证在线与离线安装。
