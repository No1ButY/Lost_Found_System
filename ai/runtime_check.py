"""Check the bundled Python, dependency origins and local model before startup."""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
import sys


def inspect_runtime(app_root):
    app_root = app_root.resolve()
    python_root = app_root / 'python'
    report = {
        'executable': sys.executable,
        'version': sys.version.split()[0],
        'isolated': bool(sys.flags.isolated),
        'no_user_site': bool(sys.flags.no_user_site),
        'sys_path': sys.path,
        'errors': [],
    }
    errors = report['errors']
    if Path(sys.executable).resolve() != (python_root / 'python.exe').resolve():
        errors.append('解释器不是安装目录中的 python/python.exe')
    if sys.version_info[:3] != (3, 13, 3):
        errors.append('内置解释器版本应为 CPython 3.13.3')
    if not sys.flags.isolated or not sys.flags.no_user_site:
        errors.append('Python 隔离模式未启用')
    if any(not Path(entry).resolve().is_relative_to(python_root) for entry in sys.path):
        errors.append('Python 搜索路径包含安装目录外的位置')
    for name in ('torch', 'numpy', 'transformers', 'fastapi', 'uvicorn'):
        try:
            module = importlib.import_module(name)
            if not Path(module.__file__).resolve().is_relative_to(python_root):
                errors.append('依赖来自安装目录外：' + name)
        except Exception as failure:
            errors.append('AI 依赖加载失败：' + name + ' (' + str(failure) + ')')
    model_root = app_root / 'models/gte-base-zh'
    for name in ('manifest.json', 'config.json', 'tokenizer.json', 'tokenizer_config.json',
                 'special_tokens_map.json', 'vocab.txt', 'model.safetensors'):
        if not (model_root / name).is_file():
            errors.append('本地模型文件缺失：' + name)
    report['ok'] = not errors
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app-root', type=Path, required=True)
    args = parser.parse_args()
    report = inspect_runtime(args.app_root)
    print(json.dumps(report, ensure_ascii=True))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
