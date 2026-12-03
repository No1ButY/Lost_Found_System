import hashlib
import json
from pathlib import Path

MODEL_NAME = "gte-base-zh"
ROOT = Path(__file__).resolve().parents[1]


def valid_file(path, entry):
    if not path.is_file() or path.stat().st_size != entry['bytes']:
        return False
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest() == entry['sha256']


def verify():
    directory = ROOT / 'models' / MODEL_NAME
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    for entry in manifest['files']:
        if not valid_file(directory / entry['name'], entry):
            raise ValueError(f"模型文件缺失、不完整或校验失败：{entry['name']}。请使用包含完整模型的发行 ZIP，或在 Git 克隆中执行 git lfs pull。")
    print(f"已校验本地模型：{manifest['repository']}@{manifest['revision']}", flush=True)


if __name__ == '__main__':
    try:
        verify()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
