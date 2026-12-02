# 本地语义模型

项目使用 `BAAI/bge-small-zh-v1.5`，配置中的架构为 `BertModel`，输出 512 维中文句向量。目录名称是 `models/`。

源码仓库包含本说明和 `bge-small-zh-v1.5/manifest.json` 校验清单。模型权重及分词器由下载脚本获取，首次准备后可离线运行；不要把下载缓存、个人数据或整个本机目录上传。

在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe ai\download_model.py
```

脚本从模型原站获取固定 revision `7999e1d3359715c523056ef9478215996d62a620`，下载前后的文件哈希核对后放入 `models/bge-small-zh-v1.5/`。该目录应包含模型权重、config.json、分词器文件和 manifest.json。AI 服务从这里离线加载，不向数据库发送模型文件。

权重 `model.safetensors` 为 95,827,648 字节，超过 GitHub 网页单文件 25 MiB 上传限制；普通源码上传只携带模型说明和校验清单。需要离线转交源码时，可以另外打包模型目录作为附件；当前历史 EXE 已包含模型，但仍使用 SQLite，不能作为本轮 MySQL 源码的安装包。

语义演示样例见 `ai/semantic-demo-cases.json` 和 `sql/02-semantic-demo.sql`。这些是人工构造用例，不代表独立评测集上的准确率，也不证明物品属于某个人。
