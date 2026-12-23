import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCUMENTS_DIR = ROOT / "documents"
CONFIG_PATH = ROOT / "config.txt"
# 快速內容（文件管理頁勾選的文件），由 services/quick_action_service.py 讀寫
QUICK_ACTIONS_PATH = ROOT / "quick_actions.json"
# Hugging Face Spaces 會自動設定 SPACE_ID；在那裡才對外開放，本機只接受自己連線
ON_SPACES = bool(os.environ.get("SPACE_ID"))
SERVER_NAME = "0.0.0.0" if ON_SPACES else "127.0.0.1"
# 公開 Demo 時鎖住的示範文件（不能修改、刪除）。Hugging Face Spaces 會自動設定 SPACE_ID，本機不受影響；
# 部署到別處時可以自己設 PROTECT_DEMO_DOCUMENTS=1
DEMO_DOCUMENTS = ("credit.md", "gym_contract.md", "insurance_policy.md")
PROTECTED_DOCUMENTS = DEMO_DOCUMENTS if ON_SPACES or os.environ.get("PROTECT_DEMO_DOCUMENTS") == "1" else ()
# 公開 Demo 還沒設定快速內容時，先放示範文件，讓訪客知道可以問什麼；本機預設不放
DEFAULT_QUICK_ACTIONS = PROTECTED_DOCUMENTS
# 每次提問交給模型的段落數；使用者可在「模型設定」調整，config.txt 的 TOP_K 是預設值
TOP_K_MIN, TOP_K_MAX, DEFAULT_TOP_K = 4, 8, 6
DEFAULT_MODEL = "models/gemma-4-26b-a4b-it"
