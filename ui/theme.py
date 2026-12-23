"""配色、字體、CDN 與深淺模式／主題色（做法沿用降雨平台 rainui/theme.py）。

深淺色：只切換 body 的 dark class，所有顏色都是 CSS 變數，不重新載入頁面；選擇記在 localStorage kb-theme。
主題色：側欄的八個小方塊，寫在 html[data-accent]，記在 localStorage kb-accent。
"""
import colorsys
import inspect
import json
from pathlib import Path
import gradio as gr

CSS_PATH = Path(__file__).with_name("styles.css")

# 預設藍：使用者指定的 #4D7FFF；on 是主要按鈕上的文字色
LIGHT = dict(bg="#F4F7FB", bar="#EAF0F7", panel="#FFFFFF", editor="#F4F7FB", input="#FFFFFF", border="#D3DCE8",
             strong="#9AAAC0", sel="#E3EBFF", text="#1A2233", muted="#56637A", accent="#2F5FE0", btn="#4D7FFF",
             hover="#6A94FF", on="#FFFFFF", err="#B3261E", err_bg="#FFF5F5")
DARK = dict(bg="#0B0E13", bar="#0F131A", panel="#0D1117", editor="#0B0E13", input="#141A23", border="#1E2632",
            strong="#334155", sel="#16244D", text="#E2E8F0", muted="#A3AFC0", accent="#9DB8FF", btn="#4D7FFF",
            hover="#6A94FF", on="#FFFFFF", err="#F85149", err_bg="#2A1416")

PAIRS = {
    "body_background_fill": "bg", "body_text_color": "text", "body_text_color_subdued": "muted",
    "background_fill_primary": "panel", "background_fill_secondary": "bar", "block_background_fill": "panel",
    "block_border_color": "border", "border_color_primary": "border", "border_color_accent": "accent",
    "color_accent": "accent", "color_accent_soft": "sel", "block_label_text_color": "muted",
    "block_title_text_color": "text", "block_info_text_color": "muted", "panel_background_fill": "panel",
    "panel_border_color": "border", "accordion_text_color": "text", "input_background_fill": "input",
    "input_background_fill_focus": "input", "input_background_fill_hover": "input", "input_border_color": "border",
    "input_border_color_focus": "btn", "input_border_color_hover": "strong", "input_placeholder_color": "muted",
    "button_primary_background_fill": "btn", "button_primary_background_fill_hover": "hover",
    "button_primary_border_color": "btn", "button_primary_border_color_hover": "hover",
    "button_primary_text_color": "on", "button_primary_text_color_hover": "on",
    "button_secondary_background_fill": "input", "button_secondary_background_fill_hover": "bar",
    "button_secondary_border_color": "border", "button_secondary_border_color_hover": "strong",
    "button_secondary_text_color": "text", "button_secondary_text_color_hover": "text",
    "table_text_color": "text", "table_border_color": "border", "table_even_background_fill": "panel",
    "table_odd_background_fill": "editor", "table_row_focus": "sel", "code_background_fill": "bar",
    "checkbox_label_background_fill": "input", "checkbox_label_background_fill_selected": "sel",
    "checkbox_label_text_color": "text", "checkbox_background_color": "input", "checkbox_border_color": "strong",
    "checkbox_background_color_selected": "btn", "checkbox_border_color_selected": "btn",
    "link_text_color": "accent", "link_text_color_hover": "accent", "link_text_color_visited": "accent",
    "error_text_color": "err", "error_background_fill": "err_bg", "error_border_color": "err",
}

# 使用者可選的主題色：(名稱, 淺色, 深色)。藍色就是上面 LIGHT／DARK 原本的配色，不另外覆寫。
# 按鈕夠亮時白字看不清楚，所以 on（按鈕文字）一律用深色。
ACCENTS = {
    "pink":   ("粉", dict(accent="#C2185B", btn="#F06BA8", hover="#F48FB1", sel="#FBE0EC", on="#3B0A21"),
               dict(accent="#F48FB1", btn="#EC4899", hover="#F472B6", sel="#3D1426", on="#2A0716")),
    "orange": ("橙", dict(accent="#C2410C", btn="#F59E5B", hover="#FBB57E", sel="#FDE6D8", on="#3B1A05"),
               dict(accent="#FDBA74", btn="#EA580C", hover="#F97316", sel="#3B1D0C", on="#FFFFFF")),
    "yellow": ("黃", dict(accent="#946200", btn="#EAB308", hover="#FACC15", sel="#FBF0C9", on="#1F1A05"),
               dict(accent="#FDE047", btn="#EAB308", hover="#FACC15", sel="#3A2F07", on="#1F1A05")),
    "green":  ("綠", dict(accent="#4E7F1F", btn="#8BC34A", hover="#9CCC65", sel="#E6F2D6", on="#14240A"),
               dict(accent="#86EFAC", btn="#2EA043", hover="#3FB950", sel="#0E2A17", on="#FFFFFF")),
    "blue":   ("藍", {k: LIGHT[k] for k in ("accent", "btn", "hover", "sel", "on")},
               {k: DARK[k] for k in ("accent", "btn", "hover", "sel", "on")}),
    "teal":   ("湖藍", dict(accent="#138A82", btn="#39C5BB", hover="#5DD3CA", sel="#D7F4F1", on="#062F2C"),
               dict(accent="#7FE0D8", btn="#39C5BB", hover="#5DD3CA", sel="#0B2B29", on="#062F2C")),
    "purple": ("紫", dict(accent="#6D28D9", btn="#A78BFA", hover="#B9A2FB", sel="#EDE5FD", on="#21104A"),
               dict(accent="#C4B5FD", btn="#7C3AED", hover="#8B5CF6", sel="#24163F", on="#FFFFFF")),
    "gray":   ("灰", dict(accent="#475569", btn="#94A3B8", hover="#A8B4C4", sel="#E5E9F0", on="#111827"),
               dict(accent="#CBD5E1", btn="#475569", hover="#64748B", sel="#1E2632", on="#FFFFFF")),
}
DEFAULT_ACCENT = "blue"
SWATCH = {"pink": "#EC4899", "orange": "#F97316", "yellow": "#EAB308", "green": "#7CB342", "blue": "#4D7FFF",
          "teal": "#39C5BB", "purple": "#A855F7", "gray": "#94A3B8"}
# 底色、框線、次要文字：換主題時把色相轉到主題色（灰色則去掉彩度）
NEUTRALS = {"bg": ["--body-background-fill", "--kb-bg"],
            "bar": ["--background-fill-secondary", "--button-secondary-background-fill-hover", "--code-background-fill"],
            "panel": ["--background-fill-primary", "--block-background-fill", "--panel-background-fill",
                      "--table-even-background-fill", "--kb-panel"],
            "editor": ["--table-odd-background-fill"],
            "input": ["--input-background-fill", "--input-background-fill-focus", "--input-background-fill-hover",
                      "--button-secondary-background-fill", "--checkbox-label-background-fill"],
            "border": ["--block-border-color", "--border-color-primary", "--panel-border-color",
                       "--input-border-color", "--button-secondary-border-color", "--table-border-color",
                       "--kb-border"],
            "strong": ["--input-border-color-hover", "--button-secondary-border-color-hover"],
            "muted": ["--body-text-color-subdued", "--block-label-text-color", "--block-info-text-color",
                      "--kb-muted"]}


def build_theme():
    theme = gr.themes.Base(primary_hue="blue", neutral_hue="slate",
                           font=["Noto Sans TC", "Microsoft JhengHei", "PingFang TC", "sans-serif"],
                           font_mono=["Consolas", "monospace"])
    allowed = set(inspect.signature(theme.set).parameters)
    values = {}
    for name, token in PAIRS.items():
        if name in allowed:
            values[name] = LIGHT[token]
        if f"{name}_dark" in allowed:
            values[f"{name}_dark"] = DARK[token]
    theme.set(**values)
    shadowless = {k: "none" for k in ("block_shadow", "input_shadow", "input_shadow_focus", "button_primary_shadow",
                                      "button_secondary_shadow", "block_label_shadow")}
    shadowless.update({f"{k}_dark": "none" for k in list(shadowless) if f"{k}_dark" in allowed})
    return theme.set(**shadowless, block_label_background_fill="transparent", block_title_background_fill="transparent",
                     block_radius="12px", input_radius="8px", button_medium_radius="8px", button_small_radius="8px",
                     button_medium_text_weight="500", button_small_text_weight="500", block_label_text_weight="500",
                     button_transform_hover="translateY(-1px)", button_transform_active="translateY(0)",
                     button_transition="background-color 160ms ease, border-color 160ms ease, transform 160ms ease")


def _hls(color: str):
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)


def _rehue(color: str, hue: float, sat_scale: float) -> str:
    _, lightness, saturation = _hls(color)
    r, g, b = colorsys.hls_to_rgb(hue, lightness, min(1.0, saturation * sat_scale))
    return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(b * 255))


def _neutral_vars(base: dict, key: str) -> str:
    hue, sat = _hls(SWATCH[key])[0], 0.0 if key == "gray" else 1.0
    return "".join(f"{var}:{_rehue(base[token], hue, sat)};" for token, names in NEUTRALS.items() for var in names)


def _accent_vars(c: dict) -> str:
    return (f"--kb-accent:{c['accent']};--color-accent:{c['accent']};--border-color-accent:{c['accent']};"
            f"--link-text-color:{c['accent']};--link-text-color-hover:{c['accent']};"
            f"--link-text-color-visited:{c['accent']};--color-accent-soft:{c['sel']};--kb-sel:{c['sel']};"
            f"--checkbox-label-background-fill-selected:{c['sel']};--table-row-focus:{c['sel']};"
            f"--input-border-color-focus:{c['btn']};--kb-btn:{c['btn']};"
            f"--button-primary-background-fill:{c['btn']};--button-primary-border-color:{c['btn']};"
            f"--button-primary-background-fill-hover:{c['hover']};--button-primary-border-color-hover:{c['hover']};"
            f"--checkbox-background-color-selected:{c['btn']};--checkbox-border-color-selected:{c['btn']};"
            f"--button-primary-text-color:{c['on']};--button-primary-text-color-hover:{c['on']};")


def base_vars_css() -> str:
    """自訂的 --kb-* 變數（styles.css 用），淺色寫在 :root、深色寫在 body.dark。"""
    def block(p):
        return (f"--kb-bg:{p['bg']};--kb-panel:{p['panel']};--kb-border:{p['border']};--kb-muted:{p['muted']};"
                f"--kb-text:{p['text']};--kb-accent:{p['accent']};--kb-btn:{p['btn']};--kb-sel:{p['sel']};"
                f"--kb-err:{p['err']};--kb-ok:{'#2E7D32' if p is LIGHT else '#7EE2A8'};")
    return f":root, body{{{block(LIGHT)}}}\nbody.dark, body.dark .gradio-container .contain{{{block(DARK)}}}"


def accent_css() -> str:
    """html[data-accent=…] 時覆寫主題色。Gradio 把變數定義在 :root 與 body.dark，所以寫在 body 上才蓋得過。"""
    rules = []
    for key, (_, light, dark) in ACCENTS.items():
        if key == DEFAULT_ACCENT:
            continue
        rules.append(f'html[data-accent="{key}"] body, html[data-accent="{key}"] body .gradio-container .contain'
                     f'{{{_accent_vars(light)}{_neutral_vars(LIGHT, key)}}}')
        rules.append(f'html[data-accent="{key}"] body.dark, '
                     f'html[data-accent="{key}"] body.dark .gradio-container .contain'
                     f'{{{_accent_vars(dark)}{_neutral_vars(DARK, key)}}}')
    return "\n".join(rules)


PALETTE_ICON = ('<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a9 9 0 1 0 0 18c1.1 0 '
                '1.7-.9 1.4-1.8-.3-.9.3-1.8 1.3-1.8H17a4 4 0 0 0 4-4c0-5-4-8.4-9-8.4z"/><circle cx="7.5" cy="11" r="1.2" '
                'fill="currentColor"/><circle cx="10" cy="7" r="1.2" fill="currentColor"/><circle cx="15" cy="7" r="1.2" '
                'fill="currentColor"/></svg>')


def palette_html() -> str:
    """右下角的畫板按鈕；點開往左上方展開四分之一圓弧的 8 個主題色。

    座標在這裡先算好（--x、--y），CSS 只做 translate，動畫才不會因為旋轉插補而跑歪；--i 決定彈出的先後。
    點擊由 THEME_JS 在瀏覽器處理，不經過伺服器。
    """
    import math
    keys, radius, items = list(ACCENTS), 132, []
    for i, key in enumerate(keys):
        angle = math.radians(90 * i / (len(keys) - 1))  # 0 = 正左方，90° = 正上方
        x, y = -radius * math.cos(angle), -radius * math.sin(angle)
        name = ACCENTS[key][0]
        items.append(f'<button type="button" class="fan-item swatch" role="menuitemradio" data-accent="{key}" '
                     f'title="{name}" aria-label="主題色：{name}" tabindex="-1" '
                     f'style="--x:{x:.1f}px;--y:{y:.1f}px;--i:{i};--sw:{SWATCH[key]}"></button>')
    return ('<div class="fan" id="kb-fan">'
            '<div class="fan-items" id="kb-fan-menu" role="menu" aria-label="主題色">' + "".join(items) + '</div>'
            f'<button type="button" class="fan-toggle" id="kb-fan-toggle" aria-label="選擇主題色" '
            f'aria-haspopup="menu" aria-expanded="false" aria-controls="kb-fan-menu" title="主題色">{PALETTE_ICON}</button>'
            '</div>')


CSS = base_vars_css() + "\n" + CSS_PATH.read_text(encoding="utf-8") + "\n" + accent_css()

# 頁面畫出來前就套上深淺色與主題色，不會先閃一下
HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.7.2/css/all.min.css" crossorigin="anonymous" referrerpolicy="no-referrer">
<script>try{var a=localStorage.getItem('kb-accent');if(a)document.documentElement.dataset.accent=a;
var t=localStorage.getItem('kb-theme')||'light';document.documentElement.style.colorScheme=t;}catch(e){}</script>
"""

# 深淺色切換與主題色都直接在瀏覽器處理，不經過 Gradio 的事件佇列。
# Gradio 會跟著系統深淺色或 ?__theme= 自己改模式，MutationObserver 會改回使用者選的。
# 分頁圖示：和側欄 logo 同一本書（Font Awesome Free 的 book-open，CC BY 4.0）；換主題色時由 JS 換顏色
FAVICON_PATH = Path(__file__).with_name("favicon.svg")
FAVICON_SVG = FAVICON_PATH.read_text(encoding="utf-8").strip()

THEME_JS = """
() => {
  if (!window.kbApplyTheme) {
    window.kbThemeMode = () => {
      let saved = null;
      try { saved = localStorage.getItem('kb-theme'); } catch (e) {}
      return saved === 'dark' ? 'dark' : 'light';
    };
    window.kbApplyTheme = (mode) => {
      const dark = mode === 'dark';
      if (document.body.classList.contains('dark') !== dark) document.body.classList.toggle('dark', dark);
      document.documentElement.style.colorScheme = mode;
      const btn = document.getElementById('theme-btn');
      if (btn) {
        btn.textContent = dark ? '☾ 深色模式' : '☀ 淺色模式';
        btn.title = dark ? '切換為淺色模式' : '切換為深色模式';
      }
    };
    const markAccent = () => {
      let accent = 'blue';
      try { accent = localStorage.getItem('kb-accent') || 'blue'; } catch (e) {}
      document.documentElement.dataset.accent = accent;
      document.querySelectorAll('.swatch').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.accent === accent)));
      const colors = __SWATCH__;
      const svg = __FAVICON__.replace(colors.blue, colors[accent] || colors.blue);
      document.querySelectorAll('link[rel~="icon"]').forEach((l) => l.remove());
      const icon = document.createElement('link');
      icon.rel = 'icon';
      icon.type = 'image/svg+xml';
      icon.href = 'data:image/svg+xml,' + encodeURIComponent(svg);
      document.head.appendChild(icon);
    };
    const fan = () => document.getElementById('kb-fan');
    const setOpen = (open, focusToggle) => {
      const f = fan();
      if (!f) return;
      f.classList.toggle('open', open);
      const toggle = document.getElementById('kb-fan-toggle');
      toggle.setAttribute('aria-expanded', String(open));
      f.querySelectorAll('.fan-item').forEach((b) => { b.tabIndex = open ? 0 : -1; });
      if (open) (f.querySelector('.swatch[aria-checked="true"]') || f.querySelector('.fan-item')).focus();
      else if (focusToggle) toggle.focus();
    };
    document.addEventListener('click', (event) => {
      const f = fan();
      if (event.target.closest('#theme-btn')) {
        const next = window.kbThemeMode() === 'dark' ? 'light' : 'dark';
        try { localStorage.setItem('kb-theme', next); } catch (e) {}
        window.kbApplyTheme(next);
        return;
      }
      if (!f) return;
      if (event.target.closest('#kb-fan-toggle')) { setOpen(!f.classList.contains('open')); return; }
      
      const sw = event.target.closest('.swatch');
      if (sw) {
        try { localStorage.setItem('kb-accent', sw.dataset.accent); } catch (e) {}
        markAccent();
        return;
      }
      if (f.classList.contains('open') && !f.contains(event.target)) setOpen(false);
    });
    document.addEventListener('keydown', (event) => {
      const f = fan();
      if (f && event.key === 'Escape' && f.classList.contains('open')) setOpen(false, true);
    });
    // Gradio 會跟著系統深淺色或 ?__theme= 自己改模式，這裡改回使用者選的
    new MutationObserver(() => {
      const want = window.kbThemeMode() === 'dark';
      if (document.body.classList.contains('dark') !== want) window.kbApplyTheme(window.kbThemeMode());
    }).observe(document.body, { attributes: true, attributeFilter: ['class'] });
    window.kbMarkAccent = markAccent;
  }
  window.kbApplyTheme(window.kbThemeMode());
  window.kbMarkAccent();
  setTimeout(() => { window.kbApplyTheme(window.kbThemeMode()); window.kbMarkAccent(); }, 1500);
}
""".replace("__SWATCH__", json.dumps(SWATCH)).replace("__FAVICON__", json.dumps(FAVICON_SVG))
