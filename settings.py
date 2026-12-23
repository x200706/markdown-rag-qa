from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCUMENTS_DIR = ROOT / "documents"
CONFIG_PATH = ROOT / "config.txt"
DEFAULT_MODEL = "gemini-flash-latest"
QUICK_ACTIONS = {
    "使用說明": "usage.md",
    "常見問題": "faq.md",
    "聯絡資訊": "contact.md",
}
