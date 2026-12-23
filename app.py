import os
import gradio as gr
from retrieval.bm25 import BM25Retriever
from services.auth_service import AuthService
from services.config_service import ConfigService
from services.document_service import DocumentService
from services.errors import AppError
from services.gemini_service import GeminiService
from services.quick_action_service import QuickActionService
from services.rag_service import RAGService
from settings import CONFIG_PATH, DEFAULT_MODEL, DEFAULT_QUICK_ACTIONS, DEFAULT_TOP_K, DOCUMENTS_DIR, ON_SPACES, PROTECTED_DOCUMENTS, QUICK_ACTIONS_PATH, SERVER_NAME
from ui.chat_tab import build_chat_tab
from ui.documents_tab import build_documents_tab
from ui.settings_view import build_settings_view
from ui.theme import CSS, FAVICON_PATH, HEAD, THEME_JS, build_theme, palette_html


if ON_SPACES:
    # 免費帳號的 Gradio Space 只能用 ZeroGPU，它啟動時要求至少有一個 GPU 函式。
    # 這個程式用不到 GPU（模型在 Google 端執行），所以只宣告、不會呼叫，也不會用掉訪客的額度。
    import spaces  # Space 環境內建，本機不需要安裝

    @spaces.GPU(duration=1)
    def zero_gpu_placeholder():
        return None


def create_app():
    config, config_error = None, ""
    config_service = ConfigService(CONFIG_PATH)
    try:
        config = config_service.load_or_default()
    except AppError as error:
        config_error = str(error)
    default_top_k = config.top_k if config else DEFAULT_TOP_K
    documents = DocumentService(DOCUMENTS_DIR, PROTECTED_DOCUMENTS)
    rag = RAGService(documents, BM25Retriever(), GeminiService(), default_top_k)
    auth = AuthService(config, config_error)
    quick = QuickActionService(QUICK_ACTIONS_PATH, documents, DEFAULT_QUICK_ACTIONS)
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
            settings_navigation = gr.Button("模型設定", elem_classes=["nav-item", "fa-button", "icon-settings"])
            # 深淺色切換：點擊由 THEME_JS 在瀏覽器處理，不經過伺服器
            gr.Button("☀ 淺色模式", size="sm", elem_id="theme-btn")
        # 右下角畫板：點開展開扇形選主題色（position: fixed，放哪裡都一樣）
        gr.HTML(palette_html(), elem_id="palette-host", padding=False)
        quick_state = gr.State([])  # 對話頁快速內容 [(按鈕文字, 檔名)]，每個 session 載入時讀最新設定
        # 三個頁面只會顯示一個；AI 回答的聲明只放在對話頁
        with gr.Column(visible=False) as documents_view:
            authenticated, login_panel, management = build_documents_tab(documents, auth, rag, quick, quick_state)
        with gr.Column(visible=False) as settings_view:
            settings = build_settings_view(default_model, default_top_k)
        with gr.Column(visible=True, elem_id="chat-view") as chat_view:
            build_chat_tab(rag, settings.key, settings.model, settings.top_k, quick_state)
            gr.HTML('<footer class="disclaimer"><i class="fa-solid fa-circle-info" aria-hidden="true"></i>'
                    'AI 回答由大型語言模型產生，可能理解錯誤或算錯數字；重要資訊請以原始文件核實。</footer>', padding=False)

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
        demo.load(None, None, [settings.key, settings.model, settings.top_k], js=settings.restore_js, api_visibility="private")
        demo.load(quick.items, outputs=[quick_state], api_visibility="private")
    return demo, port


if __name__ == "__main__":
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    try:
        demo, port = create_app()
        demo.queue(max_size=32).launch(
            server_name=SERVER_NAME, server_port=port, ssr_mode=False,
            share=False, show_error=False, theme=build_theme(), css=CSS, head=HEAD, js=THEME_JS, footer_links=[],
            favicon_path=str(FAVICON_PATH),
            blocked_paths=[str(CONFIG_PATH), str(DOCUMENTS_DIR), str(QUICK_ACTIONS_PATH)],
        )
    except AppError as error:
        print(str(error))
    except OSError:
        print("無法啟動伺服器：請檢查埠號是否被占用，或設定 PORT 為其他埠號。")
