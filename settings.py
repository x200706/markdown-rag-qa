import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCUMENTS_DIR = ROOT / "documents"
CONFIG_PATH = ROOT / "config.txt"
# 快速內容（文件管理頁勾選的文件），由 services/quick_action_service.py 讀寫
QUICK_ACTIONS_PATH = ROOT / "quick_actions.json"
# 公開 Demo 時鎖住的示範文件（不能修改、刪除）。Hugging Face Spaces 會自動設定 SPACE_ID，本機不受影響；
# 部署到別處時可以自己設 PROTECT_DEMO_DOCUMENTS=1
DEMO_DOCUMENTS = ("credit.md", "gym_contract.md", "insurance_policy.md")
PROTECTED_DOCUMENTS = DEMO_DOCUMENTS if os.environ.get("SPACE_ID") or os.environ.get("PROTECT_DEMO_DOCUMENTS") == "1" else ()
DEFAULT_MODEL = "models/gemma-4-26b-a4b-it"
