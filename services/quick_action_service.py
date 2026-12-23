"""快速內容：管理員在文件管理頁勾選哪些文件要出現在對話頁的快速按鈕，存在 quick_actions.json。"""
import json
import os
import tempfile
from pathlib import Path
from threading import RLock
from services.document_service import DocumentService
from services.errors import AppError


class QuickActionService:
    def __init__(self, path: Path, documents: DocumentService, defaults: tuple[str, ...] = ()):
        self.path, self.documents, self.defaults = path, documents, defaults
        self.lock = RLock()

    def filenames(self) -> list[str]:
        """已設定的文件檔名（照設定順序）；從沒設定過時用預設值，檔案壞掉時當作空的。"""
        with self.lock:
            try:
                data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            except FileNotFoundError:
                return list(self.defaults)
            except (OSError, UnicodeError, ValueError):
                return []
        names = data.get("filenames") if isinstance(data, dict) else None
        return [n for n in names if isinstance(n, str)] if isinstance(names, list) else []

    def items(self) -> list[tuple[str, str]]:
        """對話頁要顯示的 (按鈕文字, 檔名)：按鈕文字用文件名稱，已刪除的文件自動略過。"""
        titles = {d.filename: d.title for d in self.documents.list_documents()}
        return [(titles[name], name) for name in self.filenames() if name in titles]

    def save(self, filenames: list[str]) -> None:
        existing = {d.filename for d in self.documents.list_documents()}
        unknown = [n for n in filenames or [] if n not in existing]
        if unknown:
            raise AppError("找不到文件：" + "、".join(unknown) + "，請重新整理後再選。")
        with self.lock:
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                                 suffix=".tmp", delete=False) as stream:
                    temporary = Path(stream.name)
                    json.dump({"filenames": list(filenames or [])}, stream, ensure_ascii=False, indent=2)
                os.replace(temporary, self.path)
            except OSError:
                raise AppError("快速內容設定寫入失敗，請檢查檔案權限。") from None
            finally:
                if temporary:
                    temporary.unlink(missing_ok=True)
