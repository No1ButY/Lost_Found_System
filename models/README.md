# 本地语义模型

当前源码使用 `thenlper/gte-base-zh`，输出 768 维中文句向量，最长 512 token。查询直接编码，不使用 BGE 检索前缀；Java 使用分阶段规则，物品分至少 36 后才进行地点/日期重排，语义召回门槛为 `0.45`。完整公式、输入边界及算例见 `docs/语义检索与评分算法说明.md`。

源码上传仅包含本说明和 `gte-base-zh/manifest.json` 固定校验清单。权重与分词器由下载脚本补齐；不上传本机模型文件，也不要求 Git LFS。旧 BGE 模型作为本机历史备份保留，不作为当前源码启动模型。

首次准备或修复前，先停止当前项目服务，再双击根目录 **准备模型.cmd**。该入口需要 Python 3.13 x64，不需要预先安装 PyTorch 等 AI 依赖，只补齐或修复清单中不合格的文件。首次完整部署也可使用根目录 `部署环境.cmd`。

命令行方式：

```powershell
.\准备模型.cmd
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\prepare_model.ps1 -PythonPath "C:\Python313\python.exe"
.\.venv\Scripts\python.exe -X utf8 -B ai\download_model.py
.\.venv\Scripts\python.exe -X utf8 -B ai\check_model.py
```

`ai/check_model.py` 只读检查本地文件，不联网。`准备模型.cmd` / `ai/download_model.py` 是显式联网下载入口；正常启动不隐式下载模型。

模型固定到 revision `71ab7947d6fac5b64aa299e6e40e6c2b2e85976c`，默认来源为 `https://huggingface.co`。可通过 `准备模型.cmd -Endpoint` 或下载脚本 `--endpoint` 指定可信 HTTPS 来源，固定版本和清单校验仍然有效。脚本不从网络获取或覆盖清单。

`gte-base-zh/` 应有以下文件：

- `manifest.json`：随源码提供的仓库、固定版本、文件大小和 SHA-256。
- `config.json`、`tokenizer.json`、`tokenizer_config.json`、`special_tokens_map.json`、`vocab.txt`：模型配置及分词器。
- `model.safetensors`：204,561,688 字节，约 195.1 MiB。不要额外加入 `pytorch_model.bin`。

下载逐文件校验大小及 SHA-256，临时文件校验通过后才原子替换。断流、损坏或替换失败会清理临时文件并保留原文件；已经校验的文件直接复用。模型 JSON 和词表在 `.gitattributes` 中固定 LF，避免 Windows 换行改变清单哈希；缺失或损坏的清单应从同版本源码恢复。

当前历史 EXE 保留其原有模型与 SQLite 数据方式，未因源码改用 GTE 而更新。人工构造语义演示见 `ai/semantic-demo-cases.json` 和 `sql/02-semantic-demo.sql`；它们不代表真实用户准确率，也不能证明物品属于某个人。新旧模型及评分规则的控制实验见 `docs/模型实验总结与交接-20261203.md`。
