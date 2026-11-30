# 拾光 Vue 前端

Vue 3 单文件组件 + Vite。开发构建需要 Node.js 22.12+ 或 24+，本机验证版本为 24.13.0。生产页面由 Java 提供，不需要 Node 运行时。

在此目录运行 `npm ci`、`npm test`、`npm run build` 或 `npm run dev`。开发入口按终端显示访问 `/assets/`，API 与图片代理到 `http://127.0.0.1:8080`。统一构建请在项目根运行 `scripts/build.ps1`，Maven 自动编译此目录并打包；不要直接修改 `target/frontend`。

`src/App.vue` 组合页面；`src/components` 包含导航、搜索、卡片、申领、资料、管理列表和原生 dialog；`src/useApplication.js` 管理状态、会话、CSRF、REST 请求及 hash 页面导航；样式在 `src/style.css`。模板预编译，不使用浏览器模板编译或内联脚本，保持现有 CSP。

`tests/application.test.js` 挂载真实 Vue 组件并使用受控 HTTP 响应。它验证交互、隐私渲染和异常反馈，不替代浏览器视觉验收。真实 JAR/HTTP 检查由根目录 `scripts/verify_vue_migration.py` 提供。
