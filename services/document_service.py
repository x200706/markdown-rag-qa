import os
import re
import tempfile
from pathlib import Path
from threading import RLock
from collections.abc import Callable

from models.chunk import Document
from services.errors import AppError


def is_link(path: Path) -> bool:
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def parse_markdown(filename: str, raw: str) -> Document:
    """Small front matter subset: scalar key: value, no YAML dependency."""
    content = raw.lstrip("\ufeff")
    title = ""
    lines = content.splitlines()
    if lines and lines[0] == "---":
        end = next((i for i in range(1, len(lines)) if lines[i] == "---"), None)
        if end is not None:
            for line in lines[1:end]:
                key, sep, value = line.partition(":")
                if sep and key.strip() == "title":
                    title = value.strip().strip("\"'")
            content = "\n".join(lines[end + 1:]).strip()
    if not title:
        heading = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        title = heading.group(1).strip() if heading else Path(filename).stem
    return Document(filename, title, content, raw)


class DocumentService:
    def __init__(self, directory: Path, protected: tuple[str, ...] = ()):
        self.protected = frozenset(name.casefold() for name in protected)
        self.directory = directory.absolute()
        self.lock = RLock()
        self.on_change: Callable[[], None] = lambda: None
        try:
            if is_link(self.directory) or self.directory.resolve() != self.directory:
                raise AppError("documents/ 不可以是連結目錄。")
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise AppError("無法建立或讀取 documents/，請檢查資料夾權限。") from None
        self.root = self.directory.resolve()

    def _path(self, filename: str) -> Path:
        # ASCII filenames avoid Windows device names, ADS, slashes and Unicode tricks.
        if not isinstance(filename, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\.md", filename):
            raise AppError("Filename 必須是英數字、底線或連字號，並以 .md 結尾。")
        if Path(filename).stem.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}:
            raise AppError("Filename 不可使用系統保留名稱。")
        path = self.directory / filename
        if is_link(self.directory) or self.directory.resolve() != self.root:
            raise AppError("文件目錄已變更，請重新啟動 App。")
        if is_link(path) or path.resolve().parent != self.root:
            raise AppError("拒絕存取 documents/ 外部的檔案或連結。")
        return path

    def get_document(self, filename: str) -> Document:
        with self.lock:
            path = self._path(filename)
            try:
                return parse_markdown(filename, path.read_text(encoding="utf-8-sig"))
            except FileNotFoundError:
                raise AppError("Markdown 文件不存在。") from None
            except (OSError, UnicodeError):
                raise AppError("無法讀取文件，請確認權限及 UTF-8 編碼。") from None

    def list_documents(self) -> list[Document]:
        with self.lock:
            try:
                paths = sorted(self.directory.glob("*.md"))
                documents = []
                for path in paths:
                    # Unsafe or invalid external files are deliberately not indexed.
                    try:
                        documents.append(self.get_document(path.name))
                    except AppError:
                        continue
                return documents
            except OSError:
                raise AppError("無法列出文件，請檢查 documents/ 權限。") from None

    @staticmethod
    def _raw(title: str, content: str, existing_raw: str = "") -> str:
        if not title.strip() or "\n" in title or "\r" in title:
            raise AppError("請填入單行文件名稱。")
        doc = parse_markdown("document.md", content)
        if not doc.content.strip():
            raise AppError("Markdown 不可空白。")
        # Preserve simple metadata from external Markdown, including dates.
        metadata = {}
        for raw in (existing_raw, content):
            lines = raw.lstrip("\ufeff").splitlines()
            if lines and lines[0] == "---":
                end = next((i for i in range(1, len(lines)) if lines[i] == "---"), None)
                if end is not None:
                    for line in lines[1:end]:
                        key, sep, value = line.partition(":")
                        if sep and re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", key.strip()):
                            metadata[key.strip()] = value.strip()
        metadata["title"] = title.strip()
        header = "\n".join(f"{key}: {value}" for key, value in metadata.items())
        return f"---\n{header}\n---\n\n{doc.content.strip()}\n"

    def create_document(self, filename: str, title: str, content: str) -> None:
        with self.lock:
            path = self._path(filename)
            raw = self._raw(title, content)
            try:
                with path.open("x", encoding="utf-8") as stream:
                    stream.write(raw)
            except FileExistsError:
                raise AppError("文件已存在。") from None
            except OSError:
                raise AppError("文件寫入失敗，請檢查資料夾權限或磁碟空間。") from None
            self.on_change()

    def is_protected(self, filename: str) -> bool:
        return filename.casefold() in self.protected

    def _require_editable(self, filename: str) -> None:
        if self.is_protected(filename):
            raise AppError("這是 Demo 文件，不能修改或刪除；可以按 ＋ 新增自己的文件來試。")

    def update_document(self, filename: str, title: str, content: str) -> None:
        with self.lock:
            path = self._path(filename)
            self._require_editable(filename)
            if not path.is_file():
                raise AppError("Markdown 文件不存在。")
            raw = self._raw(title, content, self.get_document(filename).raw)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory, suffix=".tmp", delete=False) as stream:
                    temporary = Path(stream.name)
                    stream.write(raw)
                os.replace(temporary, path)
            except OSError:
                raise AppError("文件更新失敗，請檢查權限或磁碟空間。") from None
            finally:
                if temporary and temporary.exists():
                    try:
                        temporary.unlink(missing_ok=True)
                    except OSError:
                        pass  # A cleanup failure must not mask a safe write error.
            self.on_change()

    def delete_document(self, filename: str) -> None:
        with self.lock:
            path = self._path(filename)
            self._require_editable(filename)
            try:
                path.unlink()
            except FileNotFoundError:
                raise AppError("Markdown 文件不存在。") from None
            except OSError:
                raise AppError("文件刪除失敗，請檢查權限或檔案是否被占用。") from None
            self.on_change()
