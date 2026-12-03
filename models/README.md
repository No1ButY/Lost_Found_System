# 本地语义模型

默认模型是 [`thenlper/gte-base-zh`](https://huggingface.co/thenlper/gte-base-zh)，在 CPU 上生成 768 维中文句向量，最长 512 tokens。

`gte-base-zh/` 是源码版唯一模型。`model.safetensors` 为 204,561,688 字节，超过 GitHub 普通 Git 文件限制，因此用 Git LFS 跟踪；其余配置、分词文件和 `manifest.json` 直接提交。不要添加第二份 `pytorch_model.bin` 或旧模型目录。

- **直接使用**：解压发行页附带的完整 ZIP（如果已发布）。GitHub 自动生成的源码 ZIP 默认可能不包含 LFS 文件实体，单独一个小文本指针不能运行。维护者应[配置源码归档包含 LFS 对象](https://docs.github.com/en/repositories/working-with-files/managing-large-files/managing-git-lfs-objects-in-archives-of-your-repository)或提供确认含完整权重的发行附件。
- **Git 克隆**：先安装 Git LFS；克隆后若权重是指针，运行 `git lfs install` 和 `git lfs pull`。推送前用 `git lfs ls-files` 确认该权重已走 LFS。

模型固定到 `71ab7947d6fac5b64aa299e6e40e6c2b2e85976c`，许可证见[上游模型卡（MIT）](https://huggingface.co/thenlper/gte-base-zh)。部署和启动使用 `ai/check_model.py` 比对本地文件大小和 SHA-256，不会联网补文件。历史 EXE 保留旧内置模型。

语义演示样例见 `ai/semantic-demo-cases.json` 和 `sql/02-semantic-demo.sql`。这些是人工构造用例，不代表独立评测集上的准确率，也不证明物品属于某个人。
