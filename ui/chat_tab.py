import html
import gradio as gr
from models.chunk import RAGResult
from services.rag_service import RAGService
from services.errors import AppError
from settings import QUICK_ACTIONS
from ui.components import page_header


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

    def send(self, question, key, model, history):
        history = list(history or [])
        try:
            result = self.rag.answer(question, key, model)
        except AppError as error:
            return history, history, question, str(error)
        sources = format_sources(result)
        history.extend([{"role": "user", "content": question}, {"role": "assistant", "content": result.answer}])
        if result.sources:
            history.append({"role": "assistant", "content": sources,
                            "metadata": {"title": "Sources（點擊展開）", "status": "done"}})
        return history, history, "", ""

    def quick(self, label, history):
        history = list(history or [])
        try:
            content = self.rag.quick_action(QUICK_ACTIONS[label])
        except AppError as error:
            return history, history, str(error)
        history.extend([{"role": "user", "content": label}, {"role": "assistant", "content": content}])
        return history, history, ""


def build_chat_tab(rag: RAGService, key, model):
    controller = ChatController(rag)
    history = gr.State([])
    page_header("對話", "閱讀知識庫，或根據文件內容提問。", "comments")
    gr.Markdown("**快速內容**")
    with gr.Row():
        quick_buttons = [(label, gr.Button(label, size="sm")) for label in QUICK_ACTIONS]
    chatbot = gr.Chatbot(label="對話", height=500, sanitize_html=True, buttons=[], elem_id="knowledge-chatbot")
    with gr.Row(equal_height=False, elem_classes=["chat-composer"]):
        question = gr.Textbox(label="問題", placeholder="例如：病假超過三日需要什麼證明？", scale=5)
        send = gr.Button("傳送", variant="primary", scale=1, elem_classes=["fa-button", "icon-send"])
    status = gr.Markdown()
    inputs = [question, key, model, history]
    outputs = [chatbot, history, question, status]
    # Gradio session state/components, never global credentials or history.
    for trigger in [send.click, question.submit]:
        trigger(controller.send, inputs, outputs, api_visibility="private", concurrency_id="chat", concurrency_limit=1)
    for label, button in quick_buttons:
        def quick_action(previous, action=label):
            return controller.quick(action, previous)
        button.click(quick_action, [history], [chatbot, history, status], api_visibility="private", concurrency_id="chat")
