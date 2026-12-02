# 数据库 SQL

当前源码使用 MySQL 8.0.16+。执行前在 Navicat 确认目标连接和数据库；真实连接密码保存在本机 `data/database.json`，不上传。

1. 新部署执行 `01-create-database.sql`，创建并选中 `lost_found`；已有库先备份。
2. 执行 `../src/main/resources/schema.sql` 建表，或让后端首次启动自动建表。这是唯一建表来源。
3. 在已建表的项目库执行 `02-semantic-demo.sql`，追加两个虚构账号和八条物品。初始密码 `Demo123456!`；重复执行保留密码和业务状态。

旧 SQLite 保留数据迁移时，先创建空 MySQL 库并配置连接，再运行 `scripts/migrate_sqlite_to_mysql.py`；迁移之前不要启动网站或导入演示数据，否则目标非空会被拒绝。迁移成功后再导入演示 SQL。

演示查询切换“招领”，分别输入水瓶、雨遮、储蓄凭证、记事册；目标名称依次是保温杯、折叠伞、银行卡、手账簿。查询与对应名称无相同汉字。实际检索证据及限制见 `docs/MySQL语义演示验收.json`，完整部署与备份步骤见 `docs/MySQL部署与迁移.md`。
