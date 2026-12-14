"""Prepare ignored model files and news data for a fresh Windows checkout."""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

import requests

MODELS = Path("models")
DATA = Path("data")
BGE = "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/main/"
QWEN = "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/"
LLAMA = "https://github.com/ggml-org/llama.cpp/releases/download/b6500/llama-b6500-bin-win-cpu-x64.zip"


def download(name, url, expected):
    dest = MODELS / name
    if dest.is_file():
        with dest.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == expected:
                return dest
        raise RuntimeError(f"校验失败，请检查并移走文件后重试：{dest}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    print("正在下载", name)
    h = hashlib.sha256()
    with requests.get(url, stream=True, timeout=(15, 120)) as res:
        res.raise_for_status()
        with tmp.open("wb") as out:
            for block in res.iter_content(1024 * 1024):
                h.update(block)
                out.write(block)
    if h.hexdigest() != expected:
        raise RuntimeError(f"下载内容与预期哈希不符：{name}")
    tmp.replace(dest)
    return dest


def prepare():
    MODELS.mkdir(exist_ok=True)
    DATA.mkdir(exist_ok=True)
    download("tokenizer.json", BGE + "tokenizer.json",
             "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26")
    download("bge.onnx", BGE + "onnx/model_quantized.onnx",
             "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc")
    download("qwen.gguf", QWEN + "qwen2.5-1.5b-instruct-q4_k_m.gguf",
             "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e")
    runtime = MODELS / "runtime"
    if not (runtime / "llama-server.exe").exists():
        archive = download("llama-b6500.zip", LLAMA,
                           "73e00267e852e666a6fce2c3fb7a2603dd1934a37259f3f45c2c1b6983fa605a")
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if name.endswith(".dll") or name.startswith("LICENSE"):
                    z.extract(name, runtime)
            z.extract("llama-server.exe", runtime)
    if not (DATA / "archive.jsonl.gz").is_file():
        print("正在获取新闻归档，首次运行需要几分钟。")
        subprocess.run([sys.executable, "-u", "archive.py"], check=True)
    if not (DATA / "live.json").is_file():
        subprocess.run([sys.executable, "-u", "crawler.py"], check=True)
    if not (DATA / "news.db").is_file():
        subprocess.run([sys.executable, "-u", "indexer.py"], check=True)


if __name__ == "__main__":
    prepare()
