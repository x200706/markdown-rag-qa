import html
import gradio as gr
from services.auth_service import AuthService
from services.document_service import DocumentService
from services.quick_action_service import QuickActionService
from services.rag_service import RAGService
from services.errors import AppError
from ui.components import error_text, page_header


class DocumentsController:
    """All management entry points check server-side session authorization."""
    def __init__(self, documents: DocumentService, auth: AuthService, rag: RAGService):
        self.documents, self.auth, self.rag = documents, auth, rag

    def listing(self, authenticated):
        self.auth.require_admin(authenticated)
        return [(d.title, d.filename) for d in self.documents.list_documents()]

    def read(self, authenticated, filename):
        self.auth.require_admin(authenticated)
        if not filename:
            raise AppError("請先選擇文件。")
        doc = self.documents.get_document(filename)
        return doc.title, doc.filename, doc.content

    def save(self, authenticated, editing, filename, title, content):
        self.auth.require_admin(authenticated)
        if editing:
            if filename != editing:
                raise AppError("編輯時不可變更 Filename；請另建新文件。")
            self.documents.update_document(editing, title, content)
        else:
            self.documents.create_document(filename, title, content)

    def delete(self, authenticated, target, confirmation):
        self.auth.require_admin(authenticated)
        if not target or not confirmation:
            raise AppError("請先選擇文件，並勾選刪除確認。")
        self.documents.delete_document(target)


# 每打一個字只在瀏覽器裡更新預覽，不經過伺服器（以前每個字都要來回一趟，游標會卡）
PREVIEW_JS = "(body) => body"


def build_documents_tab(documents: DocumentService, auth: AuthService, rag: RAGService,
                        quick: QuickActionService, quick_state):
    controller = DocumentsController(documents, auth, rag)
    authenticated = gr.State(False)
    editing = gr.State("")
    delete_target = gr.State("")
    doc_list = gr.State([])  # [(文件名稱, 檔名), ...]，只有登入後才有內容
    page_header("文件管理", "新增、編輯與維護知識庫文件。", "file-lines")
    with gr.Column() as login_panel:
        gr.Markdown("### 管理員登入")
        if auth.uses_default_credentials():
            gr.HTML('<span class="save-hint">Demo 預設帳號 <b>admin</b>、密碼 <b>admin</b></span>')
        username = gr.Textbox(label="Username")
        password = gr.Textbox(label="Password", type="password")
        login_button = gr.Button("登入", variant="primary", elem_classes=["fa-button", "icon-login"])
        login_status = gr.Markdown(error_text(auth.config_error))
    with gr.Column(visible=False) as management:
        status = gr.Markdown()
        # ---- 列表：標題 + 鉛筆 / 垃圾桶，右上角加號新增
        with gr.Column(elem_classes=["doc-list"]) as list_panel:
            with gr.Row(elem_classes=["doc-toolbar"]):
                gr.HTML('<div class="doc-list-title">所有文件</div>', padding=False)
                refresh = gr.Button("", size="sm", scale=0, min_width=0, elem_classes=["icon-btn", "fa-button", "icon-refresh"],
                                    elem_id="doc-refresh")
                new = gr.Button("", variant="primary", size="sm", scale=0, min_width=0,
                                elem_classes=["icon-btn", "fa-button", "icon-add"], elem_id="doc-new")
                logout = gr.Button("登出", size="sm", scale=0, min_width=0, elem_classes=["fa-button", "icon-logout"])

            @gr.render(inputs=[doc_list])
            def document_rows(items):
                if not items:
                    gr.HTML('<div class="doc-empty">還沒有文件，按右上角的 ＋ 新增第一份。</div>', padding=False)
                    return
                for heading, name in items:
                    with gr.Row(elem_classes=["doc-row"], equal_height=True):
                        gr.HTML(f'<div class="doc-title">{html.escape(heading)}</div>'
                                f'<div class="doc-file">{html.escape(name)}</div>', padding=False)
                        if documents.is_protected(name):  # 真正的限制在 DocumentService，這裡只是不顯示按鈕
                            gr.HTML('<span class="doc-locked"><i class="fa-solid fa-lock" aria-hidden="true"></i>'
                                    'Demo 文件，不可修改</span>', padding=False)
                            continue
                        pencil = gr.Button("", size="sm", scale=0, min_width=0, key=f"edit-{name}",
                                           elem_classes=["icon-btn", "fa-button", "icon-edit"])
                        trash = gr.Button("", size="sm", scale=0, min_width=0, key=f"delete-{name}",
                                          elem_classes=["icon-btn", "fa-button", "icon-delete", "danger"])

                    def open_this(state, target=name):
                        return read_document(state, target)

                    def delete_this(state, target=name):
                        return request_delete(state, target)

                    pencil.click(open_this, [authenticated], editor_outputs,
                                 api_visibility="private", concurrency_id="documents")
                    trash.click(delete_this, [authenticated], delete_outputs,
                                api_visibility="private", concurrency_id="documents")

            # ---- 快速內容：勾選的文件會變成對話頁的快速按鈕
            with gr.Column(elem_classes=["quick-settings"]):
                gr.HTML('<div class="doc-list-title">快速內容</div>', padding=False)
                quick_choices = gr.CheckboxGroup(label="要顯示成快速按鈕的文件", choices=[],
                                                 info="按鈕文字用文件名稱；點了直接顯示整份文件，不經過 AI。")
                save_quick = gr.Button("儲存快速內容", variant="primary", scale=0, min_width=150,
                                       elem_classes=["fa-button", "icon-save"])
                quick_status = gr.HTML()

        # ---- 刪除確認
        with gr.Group(visible=False, elem_classes=["delete-panel"]) as delete_panel:
            delete_note = gr.Markdown()
            confirmed = gr.Checkbox(label="我確認刪除此文件（無法復原）", value=False)
            with gr.Row():
                confirm_delete = gr.Button("確認刪除", variant="stop")
                cancel_delete = gr.Button("取消")

        # ---- 編輯器：左邊 Markdown、右邊預覽
        with gr.Column(visible=False, elem_classes=["doc-editor"]) as editor:
            editor_heading = gr.Markdown("### 新增文件")
            with gr.Row():
                title = gr.Textbox(label="文件名稱", scale=3)
                filename = gr.Textbox(label="Filename（包含 .md）", placeholder="example.md", scale=2)
            with gr.Row(equal_height=True, elem_classes=["editor-split"]):
                with gr.Column(min_width=0):
                    content = gr.Textbox(label="Markdown", lines=22, max_lines=22, elem_id="md-source")
                with gr.Column(min_width=0):
                    preview = gr.Markdown(label="預覽", show_label=True, sanitize_html=True, height=560,
                                          container=True, elem_id="md-preview")
            with gr.Row():
                save = gr.Button("儲存", variant="primary", scale=0, min_width=120, elem_classes=["fa-button", "icon-save"])
                cancel = gr.Button("返回列表", scale=0, min_width=120)

    editor_outputs = [editing, editor_heading, title, filename, content, preview,
                      editor, list_panel, delete_panel, status]
    delete_outputs = [delete_target, delete_note, confirmed, delete_panel, editor, list_panel, status]

    def list_for(state):
        return controller.listing(state)

    # 文件清單一變（登入、新增、改名、刪除），勾選項目和對話頁的按鈕就跟著更新
    def sync_quick(items):
        saved = quick.filenames()
        return (gr.update(choices=[(f"{heading}（{name}）", name) for heading, name in items],
                          value=[name for _, name in items if name in saved]), quick.items(), "")

    doc_list.change(sync_quick, [doc_list], [quick_choices, quick_state, quick_status],
                    api_visibility="private", concurrency_id="documents")

    def save_quick_actions(state, selected):
        try:
            auth.require_admin(state)
            quick.save(selected)
            return quick.items(), '<span class="save-ok">✓ 已儲存，對話頁的快速內容已更新。</span>'
        except AppError as error:
            return gr.skip(), error_text(f"✗ {error}")

    save_quick.click(save_quick_actions, [authenticated, quick_choices], [quick_state, quick_status],
                     api_visibility="private", concurrency_id="documents")

    def login(user, pwd):
        try:
            if auth.authenticate(user, pwd):
                return True, gr.update(visible=False), gr.update(visible=True), "", "", list_for(True)
            message = error_text("帳號或密碼錯誤。")
        except AppError as error:
            message = error_text(error)
        return False, gr.update(visible=True), gr.update(visible=False), message, "", []

    login_button.click(login, [username, password], [authenticated, login_panel, management, login_status, password, doc_list],
                       api_visibility="private", concurrency_id="documents")

    def do_logout():
        return (False, "", "", gr.update(visible=True), gr.update(visible=False),
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
                "", "", "", "", "", "", [], "", "", False, "")

    logout.click(do_logout, outputs=[authenticated, editing, delete_target, login_panel, management,
                                     editor, delete_panel, list_panel, username, password, title, filename, content,
                                     preview, doc_list, status, delete_note, confirmed, login_status],
                 api_visibility="private", concurrency_id="documents")

    def new_document(state):
        try:
            auth.require_admin(state)
            return ("", "### 新增文件", "", gr.update(value="", interactive=True), "", "",
                    gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), "")
        except AppError as error:
            return (*[gr.skip()] * 9, error_text(error))

    new.click(new_document, [authenticated], editor_outputs, api_visibility="private", concurrency_id="documents")

    def read_document(state, name):
        try:
            heading, name, body = controller.read(state, name)
            return (name, "### 編輯文件", heading, gr.update(value=name, interactive=False), body, body,
                    gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), "")
        except AppError as error:
            return (*[gr.skip()] * 9, error_text(error))

    def save_document(state, current, name, heading, body):
        try:
            controller.save(state, current, name, heading, body)
            return list_for(state), gr.update(visible=False), gr.update(visible=True), "", "已儲存。"
        except AppError as error:
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), error_text(error)

    save.click(save_document, [authenticated, editing, filename, title, content],
               [doc_list, editor, list_panel, editing, status], api_visibility="private", concurrency_id="documents")
    cancel.click(lambda: (gr.update(visible=False), gr.update(visible=True), "", "", "", "", "", ""),
                 outputs=[editor, list_panel, editing, title, filename, content, preview, status],
                 api_visibility="private", concurrency_id="documents")

    def request_delete(state, name):
        try:
            heading, name, _ = controller.read(state, name)
            return (name, f"確定刪除「{heading}」（`{name}`）？", False, gr.update(visible=True),
                    gr.update(visible=False), gr.update(visible=True), "")
        except AppError as error:
            return "", "", False, gr.update(visible=False), gr.skip(), gr.skip(), error_text(error)

    def do_delete(state, target, check):
        try:
            controller.delete(state, target, check)
            return list_for(state), gr.update(visible=False), "", False, "已刪除。"
        except AppError as error:
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), error_text(error)

    confirm_delete.click(do_delete, [authenticated, delete_target, confirmed],
                         [doc_list, delete_panel, delete_target, confirmed, status],
                         api_visibility="private", concurrency_id="documents")
    cancel_delete.click(lambda: (gr.update(visible=False), "", False), outputs=[delete_panel, delete_target, confirmed],
                        api_visibility="private", concurrency_id="documents")

    def refresh_documents(state):
        try:
            auth.require_admin(state)
            rag.rebuild_index()
            return list_for(state), "已重新整理。"
        except AppError as error:
            return gr.skip(), error_text(error)

    refresh.click(refresh_documents, [authenticated], [doc_list, status], api_visibility="private", concurrency_id="documents")
    # 預覽只在瀏覽器端更新：fn=None + js，不排隊、不顯示進度遮罩，打字不再卡
    # 要用 change：Gradio 6.29 的 input 事件搭配純 js 不會觸發
    content.change(None, [content], [preview], js=PREVIEW_JS, queue=False, show_progress="hidden",
                   trigger_mode="multiple", api_visibility="private")

    return authenticated, login_panel, management
