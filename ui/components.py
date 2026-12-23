"""Small shared visual pieces; all document content remains in native Markdown."""
import html
import gradio as gr


def page_header(title: str, description: str, icon: str):
    return gr.HTML(f'<header class="page-header"><h1><i class="fa-solid fa-{html.escape(icon)}" aria-hidden="true"></i>'
                   f'{html.escape(title)}</h1><p>{html.escape(description)}</p></header>')


def error_text(message) -> str:
    """錯誤訊息統一用桃紅字（styles.css 的 .error-text）；沒有訊息就回空字串。"""
    return f'<span class="error-text">{html.escape(str(message))}</span>' if str(message) else ""
