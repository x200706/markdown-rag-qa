import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from google.genai import errors
from services.auth_service import AuthService
from services.config_service import Config, ConfigService
from services.document_service import DocumentService, parse_markdown
from services.errors import AppError
from services.gemini_service import GeminiService
from services.rag_service import RAGService
from services.password_service import hash_password
from retrieval.bm25 import BM25Retriever
from retrieval.chunker import chunk_document
from ui.chat_tab import ChatController, format_sources
from ui.documents_tab import DocumentsController


def gemini_text():
    *_, text = GeminiService().generate_stream("prompt", "SECRET-KEY", "test")
    return text


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_password_hash = hash_password("secret")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.docs = DocumentService(self.root / "documents")
        self.llm = Mock()
        self.llm.generate_stream.return_value = ["病假需要", "病假需要醫療證明。[1] 不存在的引用[999]"]
        self.retriever = BM25Retriever()
        self.rag = RAGService(self.docs, self.retriever, self.llm)
        self.auth = AuthService(Config("tester", self.test_password_hash))
        self.controller = DocumentsController(self.docs, self.auth, self.rag)

    def seed(self):
        self.docs.create_document("rules.md", "請假規定", "# 請假規定\n\n## 病假\n病假超過三日需要提供醫療證明。\n\n## 事假\n事假需要提前申請。")

    def test_crud_rebuild(self):
        version = self.rag.index_version
        self.controller.save(True, "", "rules.md", "規定", "## 病假\n醫療證明")
        self.assertEqual(self.rag.index_version, version + 1)
        self.assertEqual(self.controller.read(True, "rules.md")[0], "規定")
        self.assertEqual(self.retriever.retrieve("病假")[0].file, "rules.md")
        self.controller.save(True, "rules.md", "rules.md", "規定", "## 年假\n休假七日")
        self.assertEqual(self.rag.index_version, version + 2)
        self.assertEqual(self.retriever.retrieve("醫療證明"), [])
        self.assertNotIn("醫療證明", self.retriever.retrieve("病假")[0].text)
        self.assertTrue(self.retriever.retrieve("年假"))
        self.controller.delete(True, "rules.md", True)
        self.assertEqual(self.rag.index_version, version + 3)
        self.assertEqual(self.retriever.retrieve("年假"), [])
        self.assertEqual(self.docs.list_documents(), [])

    def test_filename_security(self):
        for name in ["../../config.txt", "../x.md", "C:\\x.md", "D:/x.md", "/x.md", "x.md:evil", "CON.md", "nul.md", "x..md", "x.md.", "x.MD", "a/b.md", "a\\b.md", "ＣＯＮ.md"]:
            with self.subTest(name=name):
                for operation in [lambda: self.docs.get_document(name), lambda: self.docs.create_document(name, "title", "body"), lambda: self.docs.update_document(name, "title", "body"), lambda: self.docs.delete_document(name)]:
                    with self.assertRaises(AppError):
                        operation()

    def test_symlink_rejected(self):
        self.seed()
        with patch("services.document_service.is_link", return_value=True):
            with self.assertRaises(AppError):
                self.docs.get_document("rules.md")

    def test_missing_empty_duplicate_and_failures(self):
        self.assertTrue(self.docs.directory.is_dir())
        with self.assertRaises(AppError):
            self.docs.get_document("missing.md")
        with self.assertRaises(AppError):
            self.docs.update_document("missing.md", "title", "body")
        with self.assertRaises(AppError):
            self.docs.create_document("empty.md", "title", "  ")
        self.seed()
        with self.assertRaisesRegex(AppError, "文件已存在"):
            self.seed()
        self.assertIn("醫療證明", self.docs.get_document("rules.md").content)
        with patch.object(Path, "unlink", side_effect=PermissionError):
            with self.assertRaisesRegex(AppError, "刪除失敗"):
                self.docs.delete_document("rules.md")
        with patch.object(Path, "open", side_effect=PermissionError):
            with self.assertRaisesRegex(AppError, "寫入失敗"):
                self.docs.create_document("other.md", "title", "body")
        with patch("services.document_service.os.replace", side_effect=PermissionError):
            with self.assertRaisesRegex(AppError, "更新失敗"):
                self.docs.update_document("rules.md", "title", "body")
        self.assertIn("醫療證明", self.docs.get_document("rules.md").content)

    def test_chunking_and_front_matter(self):
        doc = parse_markdown("rules.md", "---\ntitle: 請假規定\ncreated_at: 2026-10-01\n---\n# 請假規定\n## 病假\n醫療證明\n## 事假\n提前申請")
        chunks = chunk_document(doc)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0].section, "請假規定 > 病假")
        self.assertEqual(chunks[0].id, "rules-001")
        self.assertNotIn("created_at", chunks[0].text)
        self.docs.create_document("meta.md", "請假規定", doc.raw)
        self.docs.update_document("meta.md", "更新標題", "## 新段落\n內容")
        self.assertIn("created_at: 2026-10-01", self.docs.get_document("meta.md").raw)
        fenced = parse_markdown("code.md", "## 程式\n```python\n# not a heading\n```\n")
        self.assertEqual(len(chunk_document(fenced)), 1)
        code = parse_markdown("code.md", "## 程式\n```python\n" + "print('x')\n\n" * 20 + "```\n")
        code_chunks = chunk_document(code, 80)
        self.assertEqual(len(code_chunks), 1)
        self.assertTrue(code_chunks[0].text.endswith("```"))
        long_doc = parse_markdown("long.md", "## 長段落\n" + "句子。" * 100)
        self.assertTrue(all(len(c.text) <= 80 for c in chunk_document(long_doc, 80)))
        self.assertEqual(chunk_document(parse_markdown("empty.md", "")), [])

    def test_bm25_english_chinese_topk(self):
        self.seed()
        self.docs.create_document("english.md", "Help", "## Support\nContact support by email.")
        self.assertEqual(self.retriever.retrieve("EMAIL")[0].file, "english.md")
        self.assertIn("醫療證明", self.retriever.retrieve("病假醫療證明", 1)[0].text)
        self.assertEqual(len(self.retriever.retrieve("病假事假", 1)), 1)
        self.assertEqual(self.retriever.retrieve("xyzunknown"), [])
        self.assertEqual(self.retriever.retrieve(""), [])

    def test_auth_and_all_management_guards(self):
        self.assertTrue(self.auth.authenticate("tester", "secret"))
        self.assertFalse(self.auth.authenticate("tester", "wrong"))
        self.assertFalse(self.auth.authenticate("wrong", "secret"))
        for operation in [lambda: self.controller.listing(False), lambda: self.controller.read(False, "rules.md"), lambda: self.controller.save(False, "", "x.md", "title", "body"), lambda: self.controller.delete(False, "rules.md", True)]:
            with self.assertRaisesRegex(AppError, "請先登入"):
                operation()
        self.seed()
        with self.assertRaises(AppError):
            self.controller.delete(True, "rules.md", False)
        with self.assertRaises(AppError):
            self.controller.save(True, "rules.md", "rename.md", "title", "body")

    def test_config_missing_malformed(self):
        path = self.root / "config.txt"
        with self.assertRaisesRegex(AppError, "不存在"):
            ConfigService(path).load()
        with self.assertRaises(AppError):
            AuthService(None, "設定缺失").authenticate("a", "b")
        valid = f"ADMIN_USERNAME=a\nADMIN_PASSWORD_HASH={self.test_password_hash}\n"
        for text in ["bad line", "ADMIN_USERNAME=admin", valid + "TOP_K=3", valid + "TOP_K=9", valid + "PORT=no", valid + "ADMIN_USERNAME=b", valid + "API_KEY=no"]:
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(AppError):
                ConfigService(path).load()
        path.write_text(f"ADMIN_USERNAME=管理員\nADMIN_PASSWORD_HASH={hash_password('p=a')}\nGEMINI_MODEL=models/example\nTOP_K=5", encoding="utf-8")
        cfg = ConfigService(path).load()
        self.assertEqual(cfg.top_k, 5)
        self.assertTrue(AuthService(cfg).authenticate("管理員", "p=a"))

    def test_rag_sources_and_prompt(self):
        self.seed()
        result = self.rag.answer("病假需要什麼", "fake-key", "models/test")
        self.assertNotIn("[999]", result.answer)
        self.assertEqual(result.sources[0].number, 1)
        self.assertEqual(result.sources[0].chunk.file, "rules.md")
        self.assertIn("病假", format_sources(result))
        prompt, key, model = self.llm.generate_stream.call_args.args
        self.assertIn("醫療證明", prompt)
        self.assertIn("不可信資料", prompt)
        self.assertNotIn("fake-key", prompt)
        self.assertEqual(model, "models/test")

    def test_no_key_no_result_and_quick_actions(self):
        with self.assertRaisesRegex(AppError, "請先輸入"):
            self.rag.answer("病假", "", "model")
        self.assertEqual(self.rag.answer("unknown", "fake", "model").sources, ())
        self.llm.generate_stream.assert_not_called()
        self.docs.create_document("usage.md", "使用說明", "# 使用說明\n直接閱讀內容")
        chat = ChatController(self.rag)
        result = chat.quick("使用說明", "usage.md", [])
        self.assertIn("直接閱讀內容", result[0][-1]["content"])
        self.llm.generate_stream.assert_not_called()
        self.assertIn("不存在", chat.quick("常見問題", "faq.md", [])[2])
        self.assertIn("請先輸入", list(chat.send("test", "", "model", 6, []))[-1][3])
        # Controller never stores mutable per-user history or credentials.
        self.assertEqual(list(chat.send("test", "", "model", 6, []))[-1][0], [])
        self.assertEqual(chat.__dict__.keys(), {"rag"})

    def test_gemini_retries_only_when_busy(self):
        import httpx
        from google.genai import errors
        busy = errors.APIError(503, {"error": {"message": "busy"}})
        with patch("services.gemini_service.genai.Client") as client, patch("services.gemini_service.time.sleep"):
            call = client.return_value.__enter__.return_value.models.generate_content_stream
            call.side_effect = [busy, busy, [Mock(text="好"), Mock(text=None), Mock(text="了")]]
            self.assertEqual(gemini_text(), "好了")
            self.assertEqual(call.call_count, 3)
            for failure, text in ((httpx.ReadTimeout("slow"), "想太久"), (errors.APIError(504, {}), "想太久"),
                                  (errors.APIError(429, {}), "配額")):
                call.reset_mock(side_effect=True)
                call.side_effect = failure
                with self.assertRaisesRegex(AppError, text):
                    gemini_text()
                self.assertEqual(call.call_count, 1)

    def test_top_k_is_chosen_per_question(self):
        seen = []
        original = self.retriever.retrieve
        with patch.object(self.retriever, "retrieve", side_effect=lambda q, k: seen.append(k) or original(q, k)):
            self.rag.answer("病假需要什麼", "key", "model")
            self.rag.answer("病假需要什麼", "key", "model", 8)
            for bad in (3, 9, 4.5, "6"):
                with self.assertRaises(AppError):
                    self.rag.answer("病假需要什麼", "key", "model", bad)
        self.assertEqual(seen, [6, 8])

    def test_chat_streams_and_restores_on_failure(self):
        self.seed()
        chat = ChatController(self.rag)
        old = [{"role": "user", "content": "舊問題"}]
        steps = list(chat.send("病假需要什麼", "key", "model", 6, old))
        self.assertIn("思考中", steps[0][0][-1]["content"])
        self.assertEqual(steps[1][0][-1]["content"], "病假需要")
        self.assertEqual(steps[-1][1][-1]["metadata"]["title"], "Sources（點擊展開）")
        self.assertIn("醫療證明", steps[-1][1][-2]["content"])

        def broken(*_):
            yield "寫到一半"
            raise AppError("斷線")
        self.llm.generate_stream.side_effect = broken
        last = list(chat.send("病假需要什麼", "key", "model", 6, old))[-1]
        self.assertEqual(last[:3], (old, old, "病假需要什麼"))
        self.assertIn("斷線", last[3])

    def test_no_retry_after_text_started(self):
        def partial(**_):
            yield Mock(text="開頭")
            raise errors.APIError(503, {})
        with patch("services.gemini_service.genai.Client") as client:
            call = client.return_value.__enter__.return_value.models.generate_content_stream
            call.side_effect = partial
            with self.assertRaisesRegex(AppError, "暫時"):
                gemini_text()
            self.assertEqual(call.call_count, 1)

    def test_protected_demo_documents(self):
        self.seed()
        locked = DocumentService(self.root / "documents", ("rules.md",))
        controller = DocumentsController(locked, self.auth, self.rag)
        before = (self.root / "documents" / "rules.md").read_bytes()
        for name in ("rules.md", "RULES.md"):
            with self.assertRaisesRegex(AppError, "Demo 文件"):
                controller.save(True, name, name, "改名", "內容")
            with self.assertRaisesRegex(AppError, "Demo 文件"):
                controller.delete(True, name, True)
        self.assertEqual((self.root / "documents" / "rules.md").read_bytes(), before)
        controller.save(True, "", "mine.md", "訪客文件", "內容")
        controller.delete(True, "mine.md", True)
        self.assertEqual(self.docs.is_protected("rules.md"), False)

    def test_quick_action_settings(self):
        from services.quick_action_service import QuickActionService
        self.seed()
        quick = QuickActionService(self.root / "quick.json", self.docs)
        self.assertEqual(quick.items(), [])
        # 從沒設定過時顯示預設文件；管理員存過空清單就照設定，不再出現預設
        preset = QuickActionService(self.root / "preset.json", self.docs, ("rules.md", "missing.md"))
        self.assertEqual(preset.items(), [("請假規定", "rules.md")])
        preset.save([])
        self.assertEqual(preset.items(), [])
        quick.save(["rules.md"])
        self.assertEqual(quick.items(), [("請假規定", "rules.md")])
        with self.assertRaisesRegex(AppError, "找不到文件"):
            quick.save(["missing.md"])
        self.docs.delete_document("rules.md")
        self.assertEqual(quick.items(), [])  # 已刪除的文件不再出現在快速內容
        (self.root / "quick.json").write_text("not json", encoding="utf-8")
        self.assertEqual(quick.filenames(), [])

    def test_gemini_errors_are_sanitized(self):
        for code, fragment in [(400, "無效"), (401, "無效"), (403, "權限"), (404, "模型"), (429, "配額"), (503, "暫時")]:
            with patch("services.gemini_service.genai.Client") as client:
                client.return_value.__enter__.return_value.models.generate_content_stream.side_effect = errors.APIError(code, {"error": {"message": "SECRET-KEY"}})
                with self.assertRaises(AppError) as caught:
                    gemini_text()
                self.assertIn(fragment, str(caught.exception))
                self.assertNotIn("SECRET-KEY", str(caught.exception))
        with patch("services.gemini_service.genai.Client", side_effect=ConnectionError("SECRET-KEY")):
            with self.assertRaisesRegex(AppError, "連線失敗"):
                gemini_text()

    def test_gemini_success_empty_and_redaction(self):
        with patch("services.gemini_service.genai.Client") as client:
            call = client.return_value.__enter__.return_value.models.generate_content_stream
            call.return_value = [Mock(text="answer SECRET"), Mock(text="-KEY")]
            self.assertEqual(gemini_text(), "answer [REDACTED]")
            call.return_value = [Mock(text="")]
            with self.assertRaises(AppError):
                gemini_text()

    def test_ui_builds_with_isolated_initial_states(self):
        import app
        import gradio as gr
        with patch.object(app, "DOCUMENTS_DIR", self.root / "documents"), patch.object(app, "CONFIG_PATH", self.root / "missing-config.txt"), \
                patch.object(app, "QUICK_ACTIONS_PATH", self.root / "quick.json"):
            demo, port = app.create_app()
        self.assertEqual(port, 7860)
        self.assertEqual(len([b for b in demo.blocks.values() if isinstance(b, gr.Sidebar)]), 1)
        nav = [b.value for b in demo.blocks.values() if isinstance(b, gr.Button)]
        for name in ["對話", "文件管理", "模型設定"]:
            self.assertIn(name, nav)
        self.assertNotIn("清除對話", nav)
        self.assertNotIn("清除 API Key", nav)
        textboxes = [b for b in demo.blocks.values() if isinstance(b, gr.Textbox)]
        self.assertEqual(sum(b.label == "Gemini API Key" for b in textboxes), 1)
        self.assertEqual(sum(b.label == "模型 ID" for b in textboxes), 1)
        accordions = [b.label for b in demo.blocks.values() if isinstance(b, gr.Accordion)]
        self.assertFalse(any("最新回答" in label for label in accordions))
        states = [b.value for b in demo.blocks.values() if isinstance(b, gr.State)]
        self.assertIn(False, states)
        self.assertIn([], states)
        self.assertNotIn("SECRET-KEY", str(demo.config))


if __name__ == "__main__":
    unittest.main()
