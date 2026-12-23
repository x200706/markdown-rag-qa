"""產生要放到 Hugging Face Space 的檔案：python tools/build_space.py <輸出資料夾>

只複製 git 已 commit 的檔案，不含截圖；README 改用 GitHub 上的圖並加上 Space 設定。由 GitHub Actions 自動執行。
"""
import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GITHUB = "https://github.com/x200706/markdown-rag-qa"
RAW = "https://raw.githubusercontent.com/x200706/markdown-rag-qa/master/"
SKIP = ("screenshots/", "tools/", ".github/")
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
    if target.exists() and any(target.iterdir()):
        raise SystemExit("輸出資料夾必須是空的。")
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


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
