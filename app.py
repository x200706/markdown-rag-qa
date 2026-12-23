import os
import gradio as gr
from retrieval.bm25 import BM25Retriever
from services.auth_service import AuthService
from services.config_service import ConfigService
from services.document_service import DocumentService
from services.errors import AppError
from services.gemini_service import GeminiService
from services.rag_service import RAGService
from settings import CONFIG_PATH, DEFAULT_MODEL, DOCUMENTS_DIR
from ui.chat_tab import build_chat_tab
from ui.documents_tab import build_documents_tab
from ui.settings_view import build_settings_view
from ui.theme import CSS, HEAD, build_theme


def create_app():
    config, config_error = None, ""
    config_service = ConfigService(CONFIG_PATH)
    try:
        config = config_service.load()
    except AppError as error:
        config_error = str(error)
    documents = DocumentService(DOCUMENTS_DIR)
    rag = RAGService(documents, BM25Retriever(), GeminiService(), config.top_k if config else 4)
    auth = AuthService(config, config_error, config_service)
    default_model = config.model if config else DEFAULT_MODEL
    try:
        port = int(os.environ.get("PORT", config.port if config else 7860))
        if not 1024 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise AppError("PORT 環境變數必須是 1024–65535 的整數。") from None
    with gr.Blocks(title="AI 知識庫", analytics_enabled=False, fill_width=True) as demo:
        with gr.Sidebar(label="導覽", width=240, elem_id="app-sidebar"):
            gr.HTML('<div class="brand"><i class="fa-solid fa-book-open brand-icon" aria-hidden="true"></i>'
                    '<div><div class="brand-name">AI 知識庫</div><div class="brand-caption">本地 Markdown 知識庫</div></div></div>')
            chat_navigation = gr.Button("對話", variant="primary", elem_classes=["nav-item", "fa-button", "icon-chat"])
            document_navigation = gr.Button("文件管理", elem_classes=["nav-item", "fa-button", "icon-documents"])
            settings_navigation = gr.Button("設定", elem_classes=["nav-item", "fa-button", "icon-settings"])
        # Build settings components once; their values belong to each session.
        with gr.Column(visible=False) as settings_view:
            key, model = build_settings_view(default_model)
        with gr.Column(visible=True) as chat_view:
            build_chat_tab(rag, key, model)
        with gr.Column(visible=False) as documents_view:
            authenticated, login_panel, management, refresh_login, login_outputs = build_documents_tab(documents, auth, rag)

        for page, button in [("chat", chat_navigation), ("documents", document_navigation), ("settings", settings_navigation)]:
            def navigate(logged_in, target=page):
                return (gr.update(visible=target == "chat"),
                        gr.update(visible=target == "documents"), gr.update(visible=target == "settings"),
                        gr.update(visible=not logged_in), gr.update(visible=logged_in),
                        gr.update(variant="primary" if target == "chat" else "secondary"),
                        gr.update(variant="primary" if target == "documents" else "secondary"),
                        gr.update(variant="primary" if target == "settings" else "secondary"))

            button.click(navigate, [authenticated],
                         [chat_view, documents_view, settings_view, login_panel, management,
                          chat_navigation, document_navigation, settings_navigation],
                         api_visibility="private", concurrency_id="documents")
        document_navigation.click(refresh_login, outputs=login_outputs,
                                  api_visibility="private", concurrency_id="documents")
        demo.load(refresh_login, outputs=login_outputs, api_visibility="private", concurrency_id="documents")
    return demo, port


if __name__ == "__main__":
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    try:
        demo, port = create_app()
        demo.queue(max_size=32).launch(
            server_name="127.0.0.1", server_port=port,
            share=False, show_error=False, theme=build_theme(), css=CSS, head=HEAD, footer_links=[],
            blocked_paths=[str(CONFIG_PATH), str(DOCUMENTS_DIR)],
        )
    except AppError as error:
        print(str(error))
    except OSError:
        print("無法啟動伺服器：請檢查埠號是否被占用，或設定 PORT 為其他埠號。")
