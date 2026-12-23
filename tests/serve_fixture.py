"""Disposable UI test server: python -m tests.serve_fixture (no real Key)."""
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import app
from services.password_service import hash_password


class FixtureGemini:
    def generate_stream(self, prompt, api_key, model):
        text = "（離線 UI 測試回應）病假超過三日需要提供醫療證明。[1]"
        time.sleep(2)
        for end in range(4, len(text) + 4, 4):
            time.sleep(0.2)
            yield text[:end]


if __name__ == "__main__":
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    with tempfile.TemporaryDirectory(prefix="rag-ui-test-") as directory:
        root = Path(directory)
        config = root / "config.txt"
        config.write_text(f"ADMIN_USERNAME=ui-tester\nADMIN_PASSWORD_HASH={hash_password('local-demo-only')}\nPORT=7861", encoding="utf-8")
        if "--first-run" in sys.argv:
            config.unlink()
        documents = root / "documents"
        documents.mkdir()
        for source in app.DOCUMENTS_DIR.glob("*.md"):
            (documents / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        with patch.object(app, "DOCUMENTS_DIR", documents), patch.object(app, "CONFIG_PATH", config), patch.object(app, "GeminiService", FixtureGemini), \
                patch.object(app, "QUICK_ACTIONS_PATH", root / "quick_actions.json"):
            demo, port = app.create_app()
        demo.queue().launch(server_name="127.0.0.1", server_port=port, share=False,
                            show_error=False, theme=app.build_theme(), css=app.CSS, head=app.HEAD, js=app.THEME_JS, footer_links=[],
                            blocked_paths=[str(config), str(documents)])
