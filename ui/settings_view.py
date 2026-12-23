import json
from types import SimpleNamespace
import gradio as gr
from settings import TOP_K_MAX, TOP_K_MIN
from ui.components import page_header

STORAGE_KEY = "kb-gemini"
TOP_K_KEY = "kb-top-k"


def _scripts(default_model: str, default_top_k: int):
    """API Key 只在瀏覽器裡存取（localStorage），儲存、清除、帶入都不經過伺服器。"""
    name, default = json.dumps(STORAGE_KEY), json.dumps(default_model)
    ok = "(t) => `<span class=\"save-ok\">✓ ${t}</span>`"
    bad = "(t) => `<span class=\"save-error\">✗ ${t}</span>`"
    save = f"""(key, model) => {{
      const ok = {ok}, bad = {bad};
      key = (key || '').trim(); model = (model || '').trim() || {default};
      if (!key) return bad('請先輸入 API Key 再儲存。');
      // 用預設模型時不記模型名稱，之後預設改了才會跟著換
      const data = JSON.stringify({{ key, model: model === {default} ? '' : model }});
      try {{
        localStorage.setItem({name}, data);
        // 寫完再讀回來比對，真的一樣才算成功
        if (localStorage.getItem({name}) === data) return ok('已儲存在這台電腦的瀏覽器，下次開啟會自動帶入。');
      }} catch (e) {{}}
      return bad('儲存失敗：瀏覽器不允許寫入（可能是無痕模式或封鎖網站資料）。');
    }}"""
    clear = f"""() => {{
      const ok = {ok}, bad = {bad};
      try {{ localStorage.removeItem({name}); }} catch (e) {{ return ['', {default}, bad('清除失敗。')]; }}
      return ['', {default}, ok('已清除這台瀏覽器存的 Key。')];
    }}"""
    # 段落數不是機密，拉動就記住，不用按儲存；選回預設時不記，之後預設改了才會跟著換
    remember = f"""(k) => {{
      try {{
        if (k === {default_top_k}) localStorage.removeItem('{TOP_K_KEY}');
        else localStorage.setItem('{TOP_K_KEY}', String(k));
      }} catch (e) {{}}
    }}"""
    restore = f"""() => {{
      let k = {default_top_k};
      try {{
        const stored = Number(localStorage.getItem('{TOP_K_KEY}'));
        if (Number.isInteger(stored) && stored >= {TOP_K_MIN} && stored <= {TOP_K_MAX}) k = stored;
        const saved = JSON.parse(localStorage.getItem({name}) || '{{}}');
        return [saved.key || '', saved.model || {default}, k];
      }} catch (e) {{ return ['', {default}, k]; }}
    }}"""
    return save, clear, remember, restore


def build_settings_view(default_model: str, default_top_k: int):
    save_js, clear_js, remember_js, restore_js = _scripts(default_model, default_top_k)
    page_header("模型設定", "設定回答問題用的 Gemini API Key 與模型（Gemma 也用同一把 Key）。", "sliders")
    key = gr.Textbox(label="Gemini API Key", type="password", placeholder="輸入你的 API Key")
    model = gr.Textbox(label="模型 ID", value=default_model, info="預設用 Gemma；也可以填 AI Studio 列出的其他模型，例如 gemini-flash-latest。")
    top_k = gr.Slider(TOP_K_MIN, TOP_K_MAX, value=default_top_k, step=1, label="參考段落數（Top K）", buttons=[],
                      info="每次提問交給模型幾段文件。選越大越不容易漏掉條文，但會用掉比較多 Token。")
    gr.HTML('<span class="save-hint">問答速率與 Google API 層級有關：免費層級的請求額度較低，忙線時也可能要等比較久。</span>')
    with gr.Row():
        save_key = gr.Button("儲存", variant="primary", scale=0, min_width=110, elem_classes=["fa-button", "icon-save"])
        clear_key = gr.Button("清除已儲存的 Key", scale=0, min_width=170)
    key_status = gr.HTML('<span class="save-hint">Key 會存在你自己的瀏覽器，伺服器不保存；共用電腦請不要儲存。</span>')
    save_key.click(None, [key, model], [key_status], js=save_js, api_visibility="private")
    clear_key.click(None, None, [key, model, key_status], js=clear_js, api_visibility="private")
    top_k.change(None, [top_k], None, js=remember_js, api_visibility="private")
    return SimpleNamespace(key=key, model=model, top_k=top_k, restore_js=restore_js)
