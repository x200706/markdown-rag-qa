"""One place to adjust colors, fonts and the CDN assets used by the UI."""
from pathlib import Path
import gradio as gr

CSS_PATH = Path(__file__).with_name("styles.css")
CSS = CSS_PATH.read_text(encoding="utf-8")
HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.7.2/css/all.min.css" crossorigin="anonymous" referrerpolicy="no-referrer">
"""


def build_theme():
    # Exact reference swatches: #343434, #62a4dd, #d2e0eb, #ffffff.
    theme = gr.themes.Base(primary_hue="blue", neutral_hue="slate",
                           font=["Noto Sans TC", "Microsoft JhengHei", "PingFang TC", "sans-serif"],
                           font_mono=["Consolas", "monospace"])
    palette = {
        "body_background_fill": "#f5f8fb", "body_text_color": "#343434",
        "body_text_color_subdued": "#5d6b78", "background_fill_primary": "#ffffff",
        "background_fill_secondary": "#edf4f9", "block_background_fill": "#ffffff",
        "block_border_color": "#d2e0eb", "border_color_primary": "#d2e0eb",
        "border_color_accent": "#62a4dd", "color_accent_soft": "#edf4f9",
        "block_label_background_fill": "transparent", "block_label_text_color": "#5d6b78",
        "block_title_text_color": "#343434", "block_title_background_fill": "transparent",
        "block_info_text_color": "#5d6b78", "panel_background_fill": "#ffffff",
        "panel_border_color": "#d2e0eb", "accordion_text_color": "#343434",
        "input_background_fill": "#ffffff", "input_background_fill_focus": "#ffffff",
        "input_background_fill_hover": "#ffffff", "input_border_color": "#d2e0eb",
        "input_border_color_focus": "#62a4dd", "input_border_color_hover": "#9dbed8",
        "input_placeholder_color": "#6b7b89", "input_shadow": "none", "input_shadow_focus": "none",
        "block_shadow": "none",
        "button_primary_background_fill": "#62a4dd", "button_primary_background_fill_hover": "#5297d2",
        "button_primary_border_color": "#62a4dd", "button_primary_border_color_hover": "#5297d2",
        "button_primary_text_color": "#162e42", "button_primary_text_color_hover": "#162e42",
        "button_secondary_background_fill": "#ffffff", "button_secondary_background_fill_hover": "#edf4f9",
        "button_secondary_border_color": "#d2e0eb", "button_secondary_border_color_hover": "#9dbed8",
        "button_secondary_text_color": "#343434", "button_secondary_text_color_hover": "#343434",
        "button_primary_shadow": "none", "button_secondary_shadow": "none",
        "table_text_color": "#343434", "table_border_color": "#d2e0eb",
        "table_even_background_fill": "#ffffff", "table_odd_background_fill": "#f5f8fb",
        "table_row_focus": "#edf4f9", "code_background_fill": "#edf4f9",
        "checkbox_label_background_fill": "#ffffff", "checkbox_label_text_color": "#343434",
        "checkbox_background_color": "#ffffff", "checkbox_border_color": "#9dbed8",
        "link_text_color": "#286694",
    }
    # Keep this app light even when the OS/browser asks Gradio for dark mode.
    theme.set(**palette, **{f"{key}_dark": value for key, value in palette.items()})
    return theme.set(block_label_shadow="none", block_radius="12px", input_radius="8px", button_medium_radius="8px",
                     button_small_radius="8px", button_medium_text_weight="500",
                     button_small_text_weight="500", block_label_text_weight="500",
                     button_transform_hover="translateY(-1px)", button_transform_active="translateY(0)",
                     button_transition="background-color 160ms ease, border-color 160ms ease, transform 160ms ease")
