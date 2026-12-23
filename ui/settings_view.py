import gradio as gr
from ui.components import page_header


def build_settings_view(default_model: str):
    page_header("設定", "設定本次對話使用的 Gemini 服務。", "sliders")
    key = gr.Textbox(label="Gemini API Key", type="password", placeholder="輸入你的 API Key")
    model = gr.Textbox(label="模型 ID", value=default_model)
    return key, model
