# MySQL 部署与迁移

2026-12-04：数据库结构无需为分阶段检索迁移；SearchText 的名称规则、itemScore/score 字段和 名称输入清理均由 Java 运行时完成。真实检索验收只使用 `lostfound_test_*` 专用库，未触碰业务库。

当前源码使用 MySQL 8.0.16+、InnoDB 和 utf8mb4，Java SSM、MyBatis、Vue 和本地 GTE 保持原架构。当前 `dist/v1.2.0/` EXE 仍为历史 SQLite 版，没有重新制作或安装。

## 1. 创建数据库与连接账号

Windows 全新源码部署可直接双击根目录 `部署环境.cmd`，按提示隐藏输入本机 MySQL 管理员密码，自动准备空业务库、独立测试库和专用账号，再完成依赖、模型、构建及启动。已有业务配置会保留，缺测试配置时仅补建测试库；重复部署拒绝覆盖已有业务表。基础软件需预先安装，完整步骤与参数见 `源码一键部署.md`。下文为手工配置与迁移方式。

在 Navicat 使用可登录的管理员连接执行 `sql/01-create-database.sql`。Navicat 的“连接名”只是本机标签，不会创建数据库。Windows 上 `Lost_found` 可能显示为 `lost_found`，由服务器大小写设置决定。

以管理员为项目创建专用账号。以下 SQL 的密码只是示例，执行前自行替换；不要上传真实密码：

```sql
CREATE USER 'lostfound'@'localhost' IDENTIFIED BY '替换为专用密码';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
ON lost_found.* TO 'lostfound'@'localhost';
```

将 `config/database.example.json` 复制为 `data/database.json`，填写地址、端口、库名、用户名及密码。项目使用专用账号，无需使用 root；库名默认 `lost_found`，端口默认 3306。本机可以使用 `ssl_mode=DISABLED`，远程要求 REQUIRED / VERIFY_CA / VERIFY_IDENTITY，并按证书条件配置。连接信息不出现在 Java 启动命令行中。

环境变量 `LOSTFOUND_DB_HOST`、`LOSTFOUND_DB_PORT`、`LOSTFOUND_DB_DATABASE`、`LOSTFOUND_DB_USERNAME`、`LOSTFOUND_DB_PASSWORD`、`LOSTFOUND_DB_SSL_MODE` 可覆盖文件字段。`LOSTFOUND_DB_CONFIG` 或启动入口 `-DatabaseConfig` 可指定其他配置文件。

需要自动在本机创建空业务库、独立测试库及随机密码专用账号时，可用 `scripts/configure_mysql.py --admin-config 本机管理员配置.json --database lost_found`。管理员配置只需 host、port、username、password，保存在被忽略的本机目录；工具拒绝覆盖已有数据表和连接文件，不更改 root 密码。

MySQL 1045 表示账号认证被拒绝，应检查连接的地址、端口、账号及实际密码。本次现场验证 localhost 与 127.0.0.1 的 3306 端口均可使用原有 root 密码连接；Navicat 截图填写的另一密码被拒绝。无需重置数据库或 root。

## 2. 建表与启动

`src/main/resources/schema.sql` 是唯一建表来源。后端启动会在已创建的数据库内执行它，也可以在 Navicat 选中数据库后手工执行。请勿在系统库或其他项目库运行。

```powershell
.\.venv\Scripts\python.exe -m pip install -r scripts\requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start.ps1
```

测试配置为 `data/database-test.json`，数据库名必须以 `lostfound_test_` 开头，并授予该测试库 DROP 权限；`LOSTFOUND_TEST_DB_CONFIG` 可以指定配置位置。Java 集成测试独立使用该配置，每个用例前校验真实连接库名、清理七张测试表并重建默认管理员；Python 验证脚本会重置测试库中的七张业务表，绝不能指向业务库。测试数据库只对本项目测试使用，不放真实业务数据。运行多个验证脚本时依次执行，避免共用测试库互相覆盖。

当前自动入口为 `scripts/verify_mysql.py`、`scripts/test_seed_demo.py`、`scripts/verify_vue_migration.py`、`scripts/verify_startup.py` 和 `scripts/verify_search_fields.py`。迁移验证需要 SQLite 源文件，已归档时用 `--source-sqlite` 指定其位置；全新 MySQL 部署不需要旧库。`verify_account_upgrade.py` 保留 HTTP Client 供当前验证复用，其历史主程序已阻止用于 MySQL；旧 `verify_optimization.py` 已移至本机闲置归档，不作为当前入口。历史 EXE 制作入口也已阻止混合打包，不能用旧制作程序生成 MySQL 安装版。 新检索检查需要 `--runtime-root` 指向 target 内已构建副本；`verify_semantic_mysql.py` 保留旧算法的纯语义及零关键词降级断言，只能作为历史入口，当前别名规则下不使用它作为验收标准。

启动数据目录默认是项目根目录。隔离启动指定 `-DataHome target\某目录` 时，数据库配置也应显式指定测试配置；停止使用同一个 DataHome，不会停止独立 MySQL Windows 服务。数据库服务可以继续供 Navicat 和其他项目使用。

## 3. 从 SQLite 保留数据迁移

先停止使用旧 SQLite 数据目录的网站服务。不要操作桌面临时安装版或其数据。迁移目标必须为空，不能先启动后端生成管理员。示例：

```powershell
.\.venv\Scripts\python.exe scripts\migrate_sqlite_to_mysql.py --source-data data --data-dir data
```

迁移程序以只读方式打开 SQLite，使用 backup API 保存一致性快照，再验证完整性和外键。按依赖顺序迁移七张表，保留主键、密码摘要、会话版本、状态、时间与关联；旧 schema 缺少的资料字段使用默认值。MySQL 的生成列不导入。公开图片和私人证明分别在 uploads、proofs 中核对哈希，跨目录迁移不覆盖已有文件。

目标非空或字段、约束、附件校验失败时拒绝迁移或回滚数据事务，旧 SQLite 文件不删除、不自动回写。数据库建表属于 MySQL DDL，失败后可能留下空表，可修正问题后重试。迁移结果及原 SQLite 备份位于 `data/backups/before-mysql-migration-*/`。

## 4. 演示 SQL 与模型检索

在已建表的库中执行 `sql/02-semantic-demo.sql`，或运行：

```powershell
.\.venv\Scripts\python.exe scripts\seed_semantic_demo.py
```

脚本先做业务表备份；手工执行 SQL 前须自行备份。SQL 不创建数据库，不切换数据库，不删除已有记录；先在 Navicat 选中目标项目库。它创建或复用 `semantic_finder` / `semantic_owner`，初始密码均为 `Demo123456!`；重复执行不重置已有密码、账号状态或物品状态。导入包含四条寻物和四条招领，名称不加公共“测试”前缀。

| 寻物 / 搜索词 | 招领名称 | 类别 |
| --- | --- | --- |
| 水瓶 | 保温杯 | 水杯餐具 |
| 雨遮 | 折叠伞 | 雨伞 |
| 储蓄凭证 | 银行卡 | 证件卡片 |
| 记事册 | 手账簿 | 书籍文具 |

切换“招领”后搜索左栏词，避免寻物记录自身的同名匹配。查询和目标名称没有相同汉字，目标公开描述没有查询的双字关键词；实际模型召回、排名、语义分和无关查询结果分别记录在 `docs/MySQL语义演示验收.json`。这些是相近类别演示，不表示两条记录属于同一件实物；模型不能确认归属。不得为展示效果伪造结果或把人工构造样例写成独立准确率。

原 `初始化测试数据.cmd` / `scripts/seed_demo.py` 已适配 MySQL，保留原五账号、十六物品、七申请的业务回归用例；新语义 SQL 是额外的模型演示，不会重置这些历史用例。

## 5. 备份、恢复与管理员维护

```powershell
.\.venv\Scripts\python.exe scripts\backup_mysql.py
.\.venv\Scripts\python.exe scripts\backup_mysql.py --restore data\backups\某份备份.json
.\.venv\Scripts\python.exe scripts\reset_admin.py --data data
```

备份使用 InnoDB 一致性快照保存七张业务表的完整字段，恢复只接受同结构的空库。JSON 备份含密码摘要和私有内容，不上传 GitHub；上传图片和私人证明还需分别备份 `data/uploads/` 与 `data/proofs/`。正式使用可结合 MySQL 原生备份管理数据库服务，但不要把复制 data 文件夹当成 MySQL 数据库完整备份。

管理员重设是显式维护动作，先备份、保留账号编号，再更新密码及会话版本；正常启动不重设账号。维护和迁移前停止对应网站，避免跨文件的附件备份与业务写入同时进行。

## 6. GitHub 与模型目录

安装包自 2026-12-02 起按用户要求暂停更新。源码可以继续更新上传，已有 EXE 及其历史校验保留，不发布为 MySQL 安装包。优化过程中产生的旧库、备份与已结束验收副本集中保存于本机 `闲置文件和备份/`；历史报告中的原运行路径可通过归档清单定位，禁止上传该目录。

上传 src、frontend、ai、scripts、docs、sql、config、根配置及 Maven Wrapper。models 只上传 README.md 与 gte-base-zh/manifest.json；完整名单以源码更新说明为准。data、runtime、target、个人配置、管理员连接文件、数据库和附件均不上传。

项目实际使用 `thenlper/gte-base-zh`，768 维，固定 revision `71ab7947d6fac5b64aa299e6e40e6c2b2e85976c`。`models/README.md` 与 `models/gte-base-zh/manifest.json` 说明固定来源和校验；`准备模型.cmd` 或 `ai/download_model.py` 补齐模型，`ai/check_model.py` 只读校验。权重约 195.1 MiB，不放入源码网页上传；普通启动不自动下载。此次为 GTE＋分阶段算法覆写，不更换数据库连接或重置账号。
