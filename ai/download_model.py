import argparse
from http.client import HTTPException
import os
from pathlib import Path
import tempfile
import time
import urllib.parse
import urllib.request

try:
    from .check_model import MODEL_NAME, ROOT, load_manifest, valid_file, verify
except ImportError:
    from check_model import MODEL_NAME, ROOT, load_manifest, valid_file, verify


class HttpsRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        if urllib.parse.urlsplit(new_url).scheme != 'https':
            raise ValueError('拒绝将模型下载重定向到非 HTTPS 地址。')
        return super().redirect_request(request, response, code, message, headers, new_url)


def checked_endpoint(value):
    endpoint = urllib.parse.urlsplit(value)
    if endpoint.scheme != 'https' or not endpoint.hostname or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment:
        raise ValueError('模型来源必须是无账号、查询参数和片段的 HTTPS 地址。')
    return value.rstrip('/')


def download_file(opener, url, target, entry):
    for attempt in range(3):
        temporary = None
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'LostFound-Model-Preparation/1.0'})
            with tempfile.NamedTemporaryFile(prefix=f'.{target.name}.', suffix='.part', dir=target.parent, delete=False) as output:
                temporary = Path(output.name)
                with opener.open(request, timeout=90) as response:
                    if urllib.parse.urlsplit(response.geturl()).scheme != 'https':
                        raise ValueError('模型响应不是 HTTPS。')
                    length = response.headers.get('Content-Length')
                    if length is not None and int(length) != entry['bytes']:
                        raise ValueError(f"文件大小与固定清单不符：{entry['name']}")
                    received = 0
                    while chunk := response.read(1024 * 1024):
                        received += len(chunk)
                        if received > entry['bytes']:
                            raise ValueError(f"文件超出固定清单大小：{entry['name']}")
                        output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
            if not valid_file(temporary, entry):
                raise ValueError(f"文件大小或 SHA-256 校验失败：{entry['name']}")
            os.replace(temporary, target)
            return
        except (OSError, ValueError, HTTPException) as error:
            if attempt == 2:
                raise RuntimeError(f"模型下载失败，未替换原文件：{entry['name']}；{error}") from error
            print(f"下载未完成，准备重试：{entry['name']}（{attempt + 1}/3）", flush=True)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        time.sleep(2)


def download(endpoint):
    endpoint = checked_endpoint(endpoint)
    manifest = load_manifest()
    destination = ROOT / 'models' / MODEL_NAME
    opener = urllib.request.build_opener(HttpsRedirectHandler())
    print(f"模型将保存到：{destination}；来源：{endpoint}；固定版本：{manifest['revision']}。请先停止本项目服务。", flush=True)
    for entry in manifest['files']:
        target = destination / entry['name']
        if valid_file(target, entry):
            print(f"复用已校验文件：{entry['name']}", flush=True)
            continue
        print(f"下载并校验：{entry['name']}（{entry['bytes']:,} 字节）", flush=True)
        url = f"{endpoint}/{manifest['repository']}/resolve/{manifest['revision']}/{urllib.parse.quote(entry['name'], safe='')}"
        download_file(opener, url, target, entry)
    verify()
    print('模型准备完成，启动时无需联网。', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='按随源码提供的固定清单下载或修复本地 GTE 模型，不修改清单。')
    parser.add_argument('--endpoint', default='https://huggingface.co', help='可信 HTTPS 模型来源，默认 Hugging Face')
    arguments = parser.parse_args()
    try:
        download(arguments.endpoint)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
