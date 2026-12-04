import hashlib
import json
from pathlib import Path
import re

MODEL_NAME = "gte-base-zh"
REPOSITORY = "thenlper/gte-base-zh"
REVISION = "71ab7947d6fac5b64aa299e6e40e6c2b2e85976c"
MODEL_FILES = {"config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "vocab.txt", "model.safetensors"}
ROOT = Path(__file__).resolve().parents[1]


def load_manifest():
    manifest = json.loads((ROOT / 'models' / MODEL_NAME / 'manifest.json').read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or manifest.get('repository') != REPOSITORY or manifest.get('revision') != REVISION:
        raise ValueError('模型清单的仓库或固定版本不符，请恢复随源码提供的 manifest.json。')
    entries = manifest.get('files', [])
    if not isinstance(entries, list) or len(entries) != len(MODEL_FILES) or any(not isinstance(entry, dict) or not isinstance(entry.get('name'), str) for entry in entries):
        raise ValueError('模型清单的文件列表不完整或含未知文件，请恢复随源码提供的 manifest.json。')
    if {entry['name'] for entry in entries} != MODEL_FILES:
        raise ValueError('模型清单的文件列表不完整或含未知文件，请恢复随源码提供的 manifest.json。')
    for entry in entries:
        if type(entry.get('bytes')) is not int or entry['bytes'] <= 0 or not isinstance(entry.get('sha256'), str) or not re.fullmatch('[a-f0-9]{64}', entry['sha256']):
            raise ValueError('模型清单的大小或 SHA-256 无效，请恢复随源码提供的 manifest.json。')
    return manifest


def valid_file(path, entry):
    if not path.is_file() or path.stat().st_size != entry['bytes']:
        return False
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest() == entry['sha256']


def verify():
    directory = ROOT / 'models' / MODEL_NAME
    manifest = load_manifest()
    for entry in manifest['files']:
        if not valid_file(directory / entry['name'], entry):
            raise ValueError(f"模型文件缺失、不完整或校验失败：{entry['name']}。请先停止本项目服务，再双击准备模型.cmd。")
    print(f"已校验本地模型：{manifest['repository']}@{manifest['revision']}", flush=True)


if __name__ == '__main__':
    try:
        verify()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from None
