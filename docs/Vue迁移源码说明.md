# Vue 前端迁移源码说明（1.2.0，2026-11-27）

正式项目为 `D:\Lost_Found_System`。初轮迁移完成源码构建；后续按用户要求补充启动稳定性修复和 Vue 版 EXE。完整交付清单见 `dist/v1.2.0/源码更新说明-v1.2.0.md`；未上传 GitHub，未覆盖用户临时测试安装版。

## 实际更新

前端从原生 HTML/JavaScript 迁移为 Vue 3 + Vite。导航、搜索、卡片、申领、个人资料、管理列表和弹窗拆成单文件组件，统一维护响应式状态、会话/CSRF 与请求。保留既有接口、暖色样式和业务流程。增加异步搜索竞态保护、弹窗内错误反馈；明确退出或修改密码成功后清理私密草稿，会话过期则保留草稿且不自动重放写请求。

Maven 构建自动运行 Vue 测试、生产编译并打包资源，保留现有 Java 启动入口。模板预编译，CSP 不放宽。运行编译结果不需要 Node.js；开发构建需要 Node.js 22.12+ 或 24+。

## 正式项目内要上传的内容

用户自行上传 GitHub；以下路径均为真实源码位置，保留相对项目根目录的结构：

| 本地路径 | 更新内容 |
|---|---|
| `D:\Lost_Found_System\frontend\src` | Vue 入口、页面、组件、状态逻辑、CSS |
| `D:\Lost_Found_System\frontend\tests` | 实际组件交互回归测试与测试环境 |
| `D:\Lost_Found_System\frontend\index.html` | Vue 入口模板 |
| `D:\Lost_Found_System\frontend\vite.config.js` | 生产输出、开发代理、测试配置 |
| `D:\Lost_Found_System\frontend\package.json`、`package-lock.json`、`README.md` | 依赖及锁定文件、开发说明 |
| `D:\Lost_Found_System\scripts\build_frontend.ps1` | 前端依赖安装、测试、生产编译和旧生成资源清理 |
| `D:\Lost_Found_System\scripts\test_frontend.cjs` | 兼容旧测试命令的 Vue 测试入口 |
| `D:\Lost_Found_System\scripts\verify_vue_migration.py` | 隔离生产 JAR/HTTP 验证 |
| `D:\Lost_Found_System\pom.xml`、`.gitignore`、`README.md` | 统一构建、依赖目录排除、使用说明 |
| `D:\Lost_Found_System\docs\需求分析.md`、`详细设计.md`、`AI辅助说明.md` | 同步的 1.2.0 技术与行为说明 |
| `D:\Lost_Found_System\docs\测试与部署记录.md`、`手工测试用例.md`、`Vue迁移HTTP验收.json`、`Vue迁移关键词HTTP验收.json`、`Vue迁移源码说明.md` | 验证结果、限制和手工用例 |

其余后端、模型、启动入口继续保留。网页上传不会遵循 .gitignore 自动排除内容；不要上传 `frontend/node_modules`、`frontend/coverage`、`target`、`data`、`runtime`、`models`、`.m2`、`.venv`、`dist`、`安装包制作`。

## 需从 GitHub 删除的旧路径

网页上传不会自动删除旧文件，若仓库存在下列文件，需要用户自行删除：

- `src/main/resources/static/index.html`
- `src/main/resources/static/app.js`
- `src/main/resources/static/style.css`

旧安装包制作文件的远端清理清单仍按既有版本源码更新说明执行。本机 `安装包制作` 中已补充 Vue 构建依赖及前端源码白名单，但这些维护文件不上传源码仓库。

启动稳定性补充上传文件：正式项目内 `scripts/service_runtime.ps1`、`scripts/start.ps1`、`scripts/stop.ps1`、`scripts/verify_startup.py`、三个根目录 CMD、`.gitattributes`、`ai/service.py` 及 `docs/启动稳定性验收.json`。完整真实路径白名单以版本目录的源码更新说明为准。

## 验证和安装包附件

迁移阶段 32 项 Vue 交互测试、26 项 Java 集成测试通过，完整构建成功，当次 npm audit 为 0 漏洞。隔离真实 HTTP 验收覆盖关键词降级和真实 BGE 在线混合检索，两轮各 7 项通过。后续启动修复阶段重新完整构建，32 项 Vue 与 26 项 Java 测试再次通过；12 项源码启动检查、9 项离线运行包检查和 7 项图形启动器检查通过。源码检查包含 55 秒受控延迟、服务中断恢复与三个 CMD 入口。浏览器页面外观和移动端仍待人工确认；原先偶发超时未在基线复现，新增防护和日志不证明已找到唯一原因。

新版 EXE、SHA-256 校验文件、安装说明、发行说明和源码更新说明统一在 `dist/v1.2.0/`。安装器验收范围另见测试记录第 14 节；用户自行决定安装和上传。已有 `dist/v1.1.2` 保留为历史版本。
