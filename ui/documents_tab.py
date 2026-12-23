import gradio as gr
from services.auth_service import AuthService
from services.document_service import DocumentService
from services.rag_service import RAGService
from services.errors import AppError
from ui.components import page_header


class DocumentsController:
    """All management entry points check server-side session authorization."""
    def __init__(self, documents: DocumentService, auth: AuthService, rag: RAGService):
        self.documents, self.auth, self.rag = documents, auth, rag

    def listing(self, authenticated):
        self.auth.require_admin(authenticated)
        docs = self.documents.list_documents()
        return [[d.title, d.filename] for d in docs], [(f"{d.title} · {d.filename}", d.filename) for d in docs]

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


def build_documents_tab(documents: DocumentService, auth: AuthService, rag: RAGService):
    controller = DocumentsController(documents, auth, rag)
    authenticated = gr.State(False)
    editing = gr.State("")
    delete_target = gr.State("")
    initial_setup = auth.needs_initial_setup()
    page_header("文件管理", "新增、編輯與維護知識庫文件。", "file-lines")
    with gr.Column() as login_panel:
        auth_heading = gr.Markdown("### 建立管理員帳號" if initial_setup else "### 管理員登入")
        username = gr.Textbox(label="Username")
        password = gr.Textbox(label="Password", type="password")
        confirmation = gr.Textbox(label="確認密碼", type="password", visible=initial_setup)
        setup_hint = gr.Markdown("請設定至少 12 個字元的密碼。", visible=initial_setup)
        setup_button = gr.Button("建立管理員", variant="primary", visible=initial_setup, elem_classes=["fa-button", "icon-add"])
        login_button = gr.Button("登入", variant="primary", visible=not initial_setup, elem_classes=["fa-button", "icon-login"])
        login_status = gr.Markdown("" if initial_setup else auth.config_error)
    with gr.Column(visible=False) as management:
        with gr.Row():
            logout = gr.Button("登出", size="sm")
        table = gr.Dataframe(headers=["文件名稱", "Filename"], datatype=["str", "str"], interactive=False, label="文件列表")
        selected = gr.Dropdown(label="選擇文件", choices=[], interactive=True)
        with gr.Row():
            refresh = gr.Button("重新整理")
            new = gr.Button("新增文件", variant="primary", elem_classes=["fa-button", "icon-add"])
            edit = gr.Button("讀取 / 編輯", elem_classes=["fa-button", "icon-edit"])
            delete = gr.Button("刪除", elem_classes=["fa-button", "icon-delete"])
        status = gr.Markdown()
        with gr.Group(visible=False) as editor:
            title = gr.Textbox(label="文件名稱")
            filename = gr.Textbox(label="Filename（包含 .md）", placeholder="example.md")
            content = gr.Textbox(label="Markdown", lines=16)
            with gr.Accordion("Markdown Preview", open=False):
                preview = gr.Markdown(sanitize_html=True)
            with gr.Row():
                save = gr.Button("儲存", variant="primary", elem_classes=["fa-button", "icon-save"])
                cancel = gr.Button("取消")
        with gr.Group(visible=False) as delete_panel:
            delete_note = gr.Markdown()
            confirmed = gr.Checkbox(label="我確認刪除此文件（無法復原）", value=False)
            with gr.Row():
                confirm_delete = gr.Button("確認刪除", variant="stop")
                cancel_delete = gr.Button("取消刪除")

    def listing_updates(state):
        rows, choices = controller.listing(state)
        return rows, gr.update(choices=choices, value=None)

    def initialize(user, pwd, repeated):
        try:
            auth.initialize_admin(user, pwd, repeated)
            message = "管理員已建立，請登入。"
        except AppError as error:
            message = str(error)
        pending = auth.needs_initial_setup()
        return ("### 建立管理員帳號" if pending else "### 管理員登入",
                gr.update(value="", visible=pending), gr.update(visible=pending),
                gr.update(visible=pending), gr.update(visible=not pending), "", message)

    setup_button.click(initialize, [username, password, confirmation],
                       [auth_heading, confirmation, setup_hint, setup_button, login_button, password, login_status],
                       api_visibility="private", concurrency_id="documents")

    def login(user, pwd):
        try:
            ok = auth.authenticate(user, pwd)
            if ok:
                rows, choices = listing_updates(True)
                return True, gr.update(visible=False), gr.update(visible=True), "", "", rows, choices
            message = "帳號或密碼錯誤。"
        except AppError as error:
            message = str(error)
        return False, gr.update(visible=True), gr.update(visible=False), message, "", [], gr.update(choices=[], value=None)

    login_button.click(login, [username, password], [authenticated, login_panel, management, login_status, password, table, selected], api_visibility="private", concurrency_id="documents")

    def do_logout():
        return (False, "", "", gr.update(visible=True), gr.update(visible=False),
                gr.update(visible=False), gr.update(visible=False), "", "", "", "", "", "", [],
                gr.update(choices=[], value=None), "", "", False, "")

    logout.click(do_logout, outputs=[authenticated, editing, delete_target, login_panel, management,
                                     editor, delete_panel, username, password, title, filename, content, preview,
                                     table, selected, status, delete_note, confirmed, login_status], api_visibility="private", concurrency_id="documents")

    def new_document(state):
        try:
            auth.require_admin(state)
            return "", "", gr.update(value="", interactive=True), "", "", gr.update(visible=True), gr.update(visible=False), ""
        except AppError as error:
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), str(error)

    new.click(new_document, [authenticated], [editing, title, filename, content, preview, editor, delete_panel, status], api_visibility="private", concurrency_id="documents")

    def read_document(state, name):
        try:
            heading, name, body = controller.read(state, name)
            return name, heading, gr.update(value=name, interactive=False), body, body, gr.update(visible=True), gr.update(visible=False), ""
        except AppError as error:
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), str(error)

    edit.click(read_document, [authenticated, selected], [editing, title, filename, content, preview, editor, delete_panel, status], api_visibility="private", concurrency_id="documents")

    def save_document(state, current, name, heading, body):
        try:
            controller.save(state, current, name, heading, body)
            rows, choices = listing_updates(state)
            return rows, choices, gr.update(visible=False), "", "已儲存。"
        except AppError as error:
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), str(error)

    save.click(save_document, [authenticated, editing, filename, title, content], [table, selected, editor, editing, status], api_visibility="private", concurrency_id="documents")
    cancel.click(lambda: (gr.update(visible=False), "", "", "", "", ""), outputs=[editor, editing, title, filename, content, preview], api_visibility="private", concurrency_id="documents")

    def request_delete(state, name):
        try:
            controller.read(state, name)
            return name, f"確定刪除 `{name}`？", False, gr.update(visible=True), gr.update(visible=False), ""
        except AppError as error:
            return "", "", False, gr.update(visible=False), gr.skip(), str(error)

    delete.click(request_delete, [authenticated, selected], [delete_target, delete_note, confirmed, delete_panel, editor, status], api_visibility="private", concurrency_id="documents")

    def do_delete(state, target, check):
        try:
            controller.delete(state, target, check)
            rows, choices = listing_updates(state)
            return rows, choices, gr.update(visible=False), "", False, "已刪除。"
        except AppError as error:
            return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), str(error)

    confirm_delete.click(do_delete, [authenticated, delete_target, confirmed], [table, selected, delete_panel, delete_target, confirmed, status], api_visibility="private", concurrency_id="documents")
    cancel_delete.click(lambda: (gr.update(visible=False), "", False), outputs=[delete_panel, delete_target, confirmed], api_visibility="private", concurrency_id="documents")

    def refresh_documents(state):
        try:
            auth.require_admin(state)
            rag.rebuild_index()
            rows, choices = listing_updates(state)
            return rows, choices, "已重新整理。"
        except AppError as error:
            return gr.skip(), gr.skip(), str(error)

    refresh.click(refresh_documents, [authenticated], [table, selected, status], api_visibility="private", concurrency_id="documents")
    # Preview is local UI rendering, without exposing files through a public URL.
    content.change(lambda body: body, [content], [preview], api_visibility="private")
    def refresh_login():
        pending = auth.needs_initial_setup()
        return ("### 建立管理員帳號" if pending else "### 管理員登入",
                gr.update(visible=pending), gr.update(visible=pending),
                gr.update(visible=pending), gr.update(visible=not pending),
                "" if pending else auth.config_error)

    return (authenticated, login_panel, management, refresh_login,
            [auth_heading, confirmation, setup_hint, setup_button, login_button, login_status])
