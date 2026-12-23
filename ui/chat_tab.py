import html
import gradio as gr
from models.chunk import RAGResult
from services.rag_service import RAGService
from services.errors import AppError
from ui.components import error_text, page_header

THINKING = "*思考中，通常要半分鐘到一分鐘，Google 忙線時會更久…*"

# 快速內容一次放出整份文件，要從開頭讀起：把按鈕那則訊息固定在聊天框頂端。
# Gradio 更新內容後約 0.3 秒會自己捲到底，所以要固定一小段時間，之後使用者可以自由捲動。
SHOW_FROM_TOP = """() => {
    const box = document.querySelector('#knowledge-chatbot .bubble-wrap');
    const pin = () => {
        const latest = box && [...box.querySelectorAll('.user-row')].pop();
        if (latest) box.scrollTop += latest.getBoundingClientRect().top - box.getBoundingClientRect().top - 12;
    };
    pin();
    box?.addEventListener('scroll', pin);
    setTimeout(() => box?.removeEventListener('scroll', pin), 700);
}"""
# 送出問題後捲到最新訊息。停在文件開頭時，Gradio 不會自己跟著回答往下捲。
# 要和送出綁在同一個事件，另外綁一個會等到整段回答寫完才執行
FOLLOW_ANSWER = """(...inputs) => {
    const rows = () => document.querySelectorAll('#knowledge-chatbot .user-row').length;
    const before = rows(), started = Date.now();
    const timer = setInterval(() => {
        const box = document.querySelector('#knowledge-chatbot .bubble-wrap');
        const added = rows() > before;
        if (added && box) box.scrollTop = box.scrollHeight;
        if (added || Date.now() - started > 10000) clearInterval(timer);
    }, 50);
    return inputs;
}"""


def format_sources(result: RAGResult) -> str:
    if not result.sources:
        return "尚無引用來源。"
    blocks = []
    for source in result.sources:
        c = source.chunk
        # Escape source HTML, preventing local document markup from injecting UI.
        blocks.append(f"**[{source.number}] {html.escape(c.file)} > {html.escape(c.section)}**\n\n"
                      f"文件名稱：{html.escape(c.title)} · Chunk：`{c.id}`\n\n"
                      + "\n".join("> " + html.escape(line) for line in c.text.splitlines()))
    return "\n\n---\n\n".join(blocks)


class ChatController:
    def __init__(self, rag: RAGService):
        self.rag = rag

    def send(self, question, key, model, top_k, history):
        """邊寫邊顯示。history 寫完才存，中途失敗就還原對話並把問題放回輸入框。"""
        history = list(history or [])
        result = None
        try:
            for result in self.rag.answer_stream(question, key, model, top_k):
                shown = history + [{"role": "user", "content": question},
                                   {"role": "assistant", "content": result.answer or THINKING}]
                yield shown, gr.skip(), "" if not result.answer else gr.skip(), ""
        except AppError as error:
            yield history, history, question, error_text(error)
            return
        history = shown
        if result.sources:
            history.append({"role": "assistant", "content": format_sources(result),
                            "metadata": {"title": "Sources（點擊展開）", "status": "done"}})
        yield history, history, gr.skip() if result.sources else "", ""

    def quick(self, label, filename, history):
        history = list(history or [])
        try:
            content = self.rag.quick_action(filename)
        except AppError as error:
            return history, history, error_text(error)
        history.extend([{"role": "user", "content": label}, {"role": "assistant", "content": content}])
        return history, history, ""


def build_chat_tab(rag: RAGService, key, model, top_k, quick_state):
    controller = ChatController(rag)
    history = gr.State([])
    page_header("對話", "閱讀知識庫，或根據文件內容提問。", "comments")
    chatbot = gr.Chatbot(label="對話", height=500, sanitize_html=True, buttons=[], elem_id="knowledge-chatbot")
    status = gr.Markdown()

    # 快速內容由文件管理頁決定（quick_state 是 [(按鈕文字, 檔名), ...]），改了就重畫這排按鈕
    @gr.render(inputs=[quick_state])
    def quick_buttons(items):
        if not items:
            return
        with gr.Row(elem_classes=["quick-row"]):
            gr.HTML('<span class="quick-label">快速內容</span>', padding=False)
            for label, filename in items:
                button = gr.Button(label, size="sm", scale=0, min_width=0)

                def quick_action(previous, action=label, target=filename):
                    return controller.quick(action, target, previous)
                button.click(quick_action, [history], [chatbot, history, status],
                             api_visibility="private", concurrency_id="chat").then(
                                 None, None, None, js=SHOW_FROM_TOP, api_visibility="private")

    with gr.Row(equal_height=False, elem_classes=["chat-composer"]):
        question = gr.Textbox(label="問題", placeholder="輸入問題，按 Enter 傳送", scale=5)
        send = gr.Button("傳送", variant="primary", scale=1, elem_classes=["fa-button", "icon-send"])
    inputs = [question, key, model, top_k, history]
    outputs = [chatbot, history, question, status]
    # Gradio session state/components, never global credentials or history.
    # 按鈕和 Enter 共用一個事件，回答途中再送出會被忽略，不會蓋掉正在寫的回答
    gr.on([send.click, question.submit], controller.send, inputs, outputs, trigger_mode="once",
          show_progress="hidden", api_visibility="private", concurrency_id="chat", concurrency_limit=5,
          js=FOLLOW_ANSWER)
