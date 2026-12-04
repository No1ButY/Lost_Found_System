# 拾光 · 失物招领系统

管理员编辑无申领历史且未结束的信息时，点击“确认更改”即可直接生效，无需再次审核；普通用户编辑仍需审核。新发布、已有申领历史及已结束记录沿用原流程和限制。

2026-12-04 搜索框样式修复：输入时使用搜索栏统一外层焦点框，去掉内部重复边框，自动填充底色与页面一致。

已准备52条带图手测记录（56张物品示意图，标题含“【图测】”），本机刷新首页即可使用。[图片与操作清单](fixtures/manual-cases/README.md) · [逐件图片总览](fixtures/manual-cases/带图手测清单.md)。测试账号初始密码见本机data/带图手测账号.md，实际编号见data/带图手测数据.md；不要上传data。其他环境可先启动系统，再运行“准备带图手测数据.cmd”，只追加虚构样本，重复运行保留手工修改。

2026-12-04 首页分页修复：每页 12 条，适配一、二、三列卡片，末页按实际剩余条数展示。测试代码位于 `src/test/java/cn/campus/lostfound/` 和 `frontend/tests/`，检索样本定义见 `ai/search-field-cases.json`；覆写验证与样本数据库范围见 `docs/测试版覆写正式验证-20261204.md`。

2026-12-04：已将桌面测试版此前合并的 GTE、模型准备和启动校验整合为正式源码，使用“名称主检索 → itemScore ≥ 36 → 地点/日期有限重排”。模型仅处理清理后的名称，描述继续展示。具体公式、规则和算例见 [算法说明](docs/语义检索与评分算法说明.md)，覆写范围与实际验证见 [本次记录](docs/测试版覆写正式验证-20261204.md)。历史 EXE 未更新。

拾光是一个中文失物招领系统，支持失物和招领信息发布、图片上传、审核、关键词与中文语义检索、申领审批、交接记录、消息通知和账号管理。前端使用 Vue 3 + Vite，后端使用 Java SSM + MyBatis，当前源码使用 MySQL 8.0.16+ / InnoDB，语义检索使用本地 GTE 中文模型，保留原 Java 检索与评分规则（语义门槛 0.45）。

当前源码的搜索与自动推荐只用清理后的物品名称召回，描述仍正常保存和展示。类别参与物品分计算，地点和日期只在物品分通过 36 分门槛后有限重排；语义召回门槛为 0.45。正式项目已经使用 GTE，历史 BGE 和旧公式的实验记录保留原日期含义。

名称包含查询词允许按原词面路径参与匹配。例如搜索“球”允许篮球、球拍、棒球帽出现，不新增物品类型必须完全一致的过滤；候选仍须满足已有约束及 36 分综合门槛。

## 普通用户

安装包自 2026-12-02 起暂时停止更新，当前持续维护的是 MySQL 源码。正式仓库为 `No1ButY/Lost_Found_System`；当前源码采用 GTE；源码同步以仓库提交记录为准。下文源码步骤适用于仓库源码，历史 EXE 单独说明。

`dist/v1.2.0/` 是历史 SQLite 离线安装包，内置 Java 21、Python 3.13、AI 依赖和中文模型。它尚未包含本轮 MySQL、首页精简、彩蛋、Python 自检和停止提示更新。当前 MySQL 版本请按“从源码运行”操作，需预先准备 MySQL 服务；不要用旧 EXE 验证本轮迁移。

1. 安装后双击桌面或开始菜单中的“拾光失物招领系统”。
2. 等待浏览器打开 `http://127.0.0.1:8080`。
3. 点击“登录 / 注册”开始使用。
4. 使用完毕，从开始菜单选择“停止拾光系统”。

网站和模型服务默认只监听本机。安装版数据位于 `%LOCALAPPDATA%\ShiguangLostFound`，升级和卸载默认保留用户数据。备份时请先停止系统，再复制整个 `data` 目录。

以上安装入口仅描述历史 EXE。当前源码通过 `scripts/start.ps1` 启动，连接配置放在 `data/database.json`，网站不再读取 SQLite 文件。

## 从源码运行

Windows 推荐双击根目录 **部署环境.cmd**，统一检查基础软件、准备 Python 依赖、配置 MySQL、下载模型、构建测试并启动。基础软件需先安装；已有数据库配置会复用，首次建库在本机隐藏输入管理员密码。完整流程及参数见 [源码一键部署](docs/源码一键部署.md)。下方保留分步操作方式。

源码开发需要：

- JDK 21 或更高版本；启动优先使用 `JAVA_HOME`，未设置时从 `PATH` 查找 Java
- MySQL 8.0.16+（建议使用受维护的 MySQL 发行版本）
- Maven 3.9+，或直接使用项目自带的 `mvnw.cmd`
- Python 3.13（用于本地 AI 服务）
- Node.js 24.x（推荐），或 22.x（至少 22.12）/26+；不支持 23.x、25.x（仅用于前端构建）

首次准备 AI 环境：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ai\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r scripts\requirements.txt
.\准备模型.cmd
```

先执行 `sql/01-create-database.sql` 创建 `lost_found` 库，将 `config/database.example.json` 复制到 `data/database.json` 并填写专用账号。后端首次启动执行 `src/main/resources/schema.sql` 建表。Java 测试需独立的 `lostfound_test_*` 库及 `data/database-test.json`，不得使用业务库。建库、账号、旧数据迁移和 Navicat 1045 故障处理见 [MySQL 部署与迁移](docs/MySQL部署与迁移.md)。

若需保留原 SQLite 数据，应在首次 MySQL 启动前迁移至空库；不要先启动生成管理员再导入。`scripts/migrate_sqlite_to_mysql.py` 保留账号编号、密码摘要、状态、关联和附件，并先创建 SQLite 一致性备份，拒绝覆盖非空目标库。

构建和启动：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1
```

停止服务：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\stop.ps1
```

启动和停止必须使用相同的数据目录。双击根目录入口默认管理项目根目录的数据；如果启动时指定了 `-DataHome`，停止时也须传入同一路径，例如 `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\stop.ps1 -DataHome target\review-preview-20261201`。没有找到该目录的运行服务时，脚本会明确提示数据目录，不再显示“已停止”。

项目构建会自动执行前端测试、生产编译和基于真实 MySQL 的 Java 测试及打包。构建产物位于 `target/`；数据库记录保存在 MySQL，附件、连接配置和凭据位于 `data/`，日志位于 `runtime/`。这些目录不上传公开仓库。

## SQL 与语义演示

`sql/01-create-database.sql` 创建数据库，`src/main/resources/schema.sql` 是唯一建表来源，`sql/02-semantic-demo.sql` 追加两组演示账号、四组寻物/招领记录。也可运行 `.\.venv\Scripts\python.exe scripts\seed_semantic_demo.py`，脚本先备份业务表再导入，重复执行保留现有账号密码及物品状态。

演示查询包含“水瓶 → 保温杯”“雨遮 → 折叠伞”“储蓄凭证 → 银行卡”“记事册 → 手账簿”。每组名称没有相同汉字，目标公开文本不直接包含查询词；在“招领”中搜索可对照模型召回。演示账号 `semantic_finder`、`semantic_owner` 的初始密码为 `Demo123456!`，仅供虚构演示，不作为正式用户。迁移时的 BGE 演示结果保存在 `docs/MySQL语义演示验收.json`，当时物品描述仍参与模型输入，不作为本次 GTE 排除描述后的验收；当前源码的验证见随附测试与部署记录。构造样例不代表独立准确率。

## 模型文件

模型目录名为 `models/`，当前源码使用 `thenlper/gte-base-zh`（BERT 架构，768 维），固定 revision 为 `71ab7947d6fac5b64aa299e6e40e6c2b2e85976c`。查询直接编码，不添加旧 BGE 检索前缀；Java 使用分阶段规则：关键词 0.25、语义 0.45、可比较类别 0.15 组成物品分，原始 itemScore 至少 36；地点与日期再有限重排。语义召回门槛为 0.45，详见算法说明。

当前源码上传仅需包含 `models/README.md` 和 `models/gte-base-zh/manifest.json`，不直接上传约 195.1 MiB 的权重。首次统一部署会准备模型；也可先停止本项目服务，再双击 `准备模型.cmd` 单独补齐。下载固定版本文件并逐项校验大小和 SHA-256；校验失败不替换原文件。日常 `启动系统.cmd` 只检查本地模型，不联网下载；缺失或损坏时按提示重新准备。详见 [模型目录说明](models/README.md)。

## 前端开发

在 `frontend/` 中执行 `npm ci` 和 `npm run dev` 可以单独调试页面。开发服务器会把 `/api` 和 `/media` 转发到本地 Java 服务。生产运行仍使用项目根目录的启动入口。

## 目录说明

| 目录 | 用途 |
| --- | --- |
| `frontend/` | Vue 页面、组件、样式和前端测试 |
| `src/` | Java SSM 后端源码 |
| `ai/` | 本地 GTE 语义检索服务、模型准备与完整性检查 |
| `scripts/` | 构建、启动、停止、测试和维护脚本 |
| `docs/` | 需求、设计、AI 说明和验证记录 |
| `data/` | MySQL 连接配置、附件、凭据和本机测试账号；历史备份归入闲置文件和备份 |
| `sql/`、`config/` | 建库与语义演示 SQL、连接配置示例 |
| `models/` | 本地中文语义模型 |
| `target/` | 构建产物和隔离验证数据 |
| `dist/` | 当前源码上传说明与停更前的历史安装包 |
| `fixtures/manual-cases/` | 可上传的虚构带图测试样本与手工步骤 |
| `闲置文件和备份/` | 分类归档、校验清单与恢复说明，仅本机保留 |

安装包制作工具和仅本机使用的缓存集中在 `安装包制作/`，不属于普通源码运行必需内容。

## 准备上传 GitHub

正式源码在 `D:/Lost_Found_System`。本机打开 `dist/v1.2.0/源码更新说明-v1.2.0.md`，按其中逐文件白名单保持相对目录上传到已有仓库 `No1ButY/Lost_Found_System`，并核对“需要从 GitHub 删除的旧路径”。网页上传不会自动排除 `.gitignore` 内容，也不会自动删除旧文件。

源码包括 `src/`、`frontend/`（去除 node_modules）、`ai/`、`scripts/`、`docs/`、`fixtures/`、`sql/`、`config/`、`.mvn/`、根目录源码入口及说明；模型只含 README 与 GTE manifest。不要整包上传项目目录，尤其不要上传 `data/`、`runtime/`、`target/`、`dist/`、依赖环境、模型权重、`安装包制作/` 和 `闲置文件和备份/`。52 条带图用例的公开源文件保留，真实数据库编号、密码和上传附件仅留在本机。

整理范围与验证见 [上传前整理记录](docs/上传前整理记录-20261204.md)。安装包继续停更。2026-12-04 用户已授权将本次正式源码同步到上述仓库 main 分支；同步范围和历史记录见整理记录。

## 验证

常用检查包括：

```powershell
node scripts\test_frontend.cjs
python scripts\verify_vue_migration.py
python -m py_compile ai\service.py ai\check_model.py ai\runtime_check.py
```

自动检查、真实 HTTP 验证和人工浏览器外观验收的状态，见 `docs/测试与部署记录.md`。接口验证通过不等同于真实浏览器外观验收通过。

## 限制与安全

- 当前源码仅使用 MySQL，不自动回退 SQLite。旧 SQLite 文件保留作为备份，不代表自动同步两种数据库。
- 网站和 AI 服务默认只绑定回环地址，不是公网部署方案。
- 安装包构建机要求 Windows x64 和 Python 3.13；安装后的使用电脑不依赖系统 Python，Python 3.14 也不会被安装包调用。
- 默认管理员密码只用于全新数据库，首次登录后请立即修改；不要提交 `data/admin-credentials.txt` 或真实业务数据。
- 模型下载需要网络；安装包使用已缓存并校验过的模型，不在运行时联网下载。

## 文档入口

- [文档目录说明](docs/README.md)
- [需求分析](docs/需求分析.md)
- [详细设计](docs/详细设计.md)
- [AI 辅助说明](docs/AI辅助说明.md)
- [测试与部署记录](docs/测试与部署记录.md)
- [语义检索与评分算法说明](docs/语义检索与评分算法说明.md)
- [2026-12-03 模型控制实验与交接（合并前记录）](docs/模型实验总结与交接-20261203.md)
