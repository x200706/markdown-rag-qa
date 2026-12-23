"""把已 commit 的程式推到 Hugging Face Space：python tools/deploy_space.py

需要先登入一次（hf auth login）。只上傳 git 已 commit 的檔案，不含截圖；README 改用 GitHub 上的圖並加上 Space 設定。
"""
import io
import subprocess
import tarfile
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
SPACE = "x200706/markdown-rag-qa"
GITHUB = "https://github.com/x200706/markdown-rag-qa"
RAW = "https://raw.githubusercontent.com/x200706/markdown-rag-qa/master/"
SKIP = ("screenshots/", "tools/")
HEADER = """---
title: AI 知識庫
emoji: 📖
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: {gradio}
python_version: '3.12'
app_file: app.py
pinned: false
license: mit
short_description: 對 Markdown 文件發問，回答附出處
---

原始碼：{github}

"""


def build(target: Path) -> None:
    archive = subprocess.run(["git", "archive", "HEAD"], cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar.getmembers():
            if member.isfile() and not member.name.startswith(SKIP):
                path = target / member.name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(tar.extractfile(member).read())
    requirements = (target / "requirements.txt").read_text(encoding="utf-8").splitlines()
    gradio = next(line.split("==")[1] for line in requirements if line.startswith("gradio=="))
    readme = target / "README.md"
    text = readme.read_text(encoding="utf-8").replace("](screenshots/", f"]({RAW}screenshots/")
    readme.write_text(HEADER.format(gradio=gradio, github=GITHUB) + text, encoding="utf-8", newline="\n")


def main() -> None:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    with tempfile.TemporaryDirectory() as folder:
        build(Path(folder))
        # delete_patterns：Space 上多出來的舊檔一起刪掉，保持和 repo 一致
        HfApi().upload_folder(repo_id=SPACE, repo_type="space", folder_path=folder, delete_patterns="*",
                              commit_message=f"同步自 GitHub {commit}")
    print(f"已推到 https://huggingface.co/spaces/{SPACE}（{commit}）")


if __name__ == "__main__":
    main()
