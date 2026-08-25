"""Modern Dark Glassmorphism Design System and Stylesheet for Glance."""

from __future__ import annotations
import re
import html


class GlanceTheme:
    """Color palette and design tokens."""
    BG_DARK = "#0e1017"
    BG_CARD = "#161822"
    BG_SURFACE = "#1e2130"
    BG_HOVER = "#2a2e42"
    
    BORDER_LIGHT = "rgba(255, 255, 255, 0.08)"
    BORDER_ACCENT = "#6366f1"
    
    ACCENT_PRIMARY = "#7c3aed"  # Electric Violet
    ACCENT_SECONDARY = "#6366f1"  # Indigo
    ACCENT_CYAN = "#06b6d4"  # Cyan
    
    TEXT_PRIMARY = "#f8fafc"
    TEXT_SECONDARY = "#94a3b8"
    TEXT_MUTED = "#64748b"
    
    SUCCESS = "#10b981"
    WARNING = "#f59e0b"
    DANGER = "#ef4444"


MAIN_STYLESHEET = """
QWidget {
    color: #f8fafc;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #0e1017;
}

QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    border: none;
    background: #12141c;
    width: 6px;
    margin: 0px;
    border-radius: 3px;
}

QScrollBar::handle:vertical {
    background: #2a2e42;
    min-height: 20px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: #6366f1;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: #161822;
    border-radius: 12px;
}

QTabBar::tab {
    background: #12141c;
    color: #94a3b8;
    padding: 10px 20px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background: #1e2130;
    color: #f8fafc;
    border-bottom: 2px solid #7c3aed;
}

QTabBar::tab:hover:!selected {
    background: #1a1c28;
    color: #cbd5e1;
}

/* Input Fields */
QLineEdit, QTextEdit, QPlainTextEdit {
    background-color: #12141c;
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    padding: 8px 12px;
    selection-background-color: #7c3aed;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #7c3aed;
    background-color: #161824;
}

/* Dropdown */
QComboBox {
    background-color: #12141c;
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    padding: 6px 12px;
}

QComboBox:focus {
    border: 1px solid #7c3aed;
}

QComboBox QAbstractItemView {
    background-color: #161822;
    color: #f8fafc;
    selection-background-color: #7c3aed;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    outline: none;
}

/* Push Buttons */
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7c3aed, stop:1 #6366f1);
    color: #ffffff;
    font-weight: 600;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
}

QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8b5cf6, stop:1 #7c3aed);
}

QPushButton:pressed {
    background: #5b21b6;
}

QPushButton:disabled {
    background: #2a2e42;
    color: #64748b;
}

QPushButton#secondaryBtn {
    background: #1e2130;
    color: #cbd5e1;
    border: 1px solid rgba(255, 255, 255, 0.1);
}

QPushButton#secondaryBtn:hover {
    background: #2a2e42;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.2);
}

QPushButton#iconBtn {
    background: transparent;
    border: none;
    padding: 4px;
    border-radius: 6px;
}

QPushButton#iconBtn:hover {
    background: rgba(255, 255, 255, 0.1);
}
"""


def render_markdown_to_html(md_text: str) -> str:
    """Converts Markdown formatted response into modern styled HTML for QTextBrowser."""
    if not md_text:
        return ""

    # Escape raw HTML
    text = md_text

    # Code blocks ```lang ... ```
    def _code_repl(m):
        lang = m.group(1) or ""
        code = html.escape(m.group(2).strip())
        return f"""
        <div style="background-color: #0b0d13; border: 1px solid rgba(255,255,255,0.1); border-radius: 8px; margin: 10px 0; overflow: hidden;">
            <div style="background-color: #161822; padding: 4px 10px; font-size: 11px; color: #94a3b8; font-family: monospace; border-bottom: 1px solid rgba(255,255,255,0.06);">
                {lang.upper() if lang else 'CODE'}
            </div>
            <pre style="margin: 0; padding: 10px; color: #38bdf8; font-family: 'Consolas', 'Courier New', monospace; font-size: 12px; white-space: pre-wrap; line-height: 1.4;">{code}</pre>
        </div>
        """
    text = re.sub(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)```", _code_repl, text)

    # Inline code `code`
    text = re.sub(r"`([^`]+)`", r"<code style='background-color: #1e2130; color: #38bdf8; padding: 2px 5px; border-radius: 4px; font-family: monospace; font-size: 12px;'>\1</code>", text)

    # Headers
    text = re.sub(r"^### (.*?)$", r"<h3 style='color: #f8fafc; font-size: 14px; margin-top: 14px; margin-bottom: 6px; font-weight: 700;'>\1</h3>", text, flags=re.MULTILINE)
    text = re.sub(r"^## (.*?)$", r"<h2 style='color: #f8fafc; font-size: 16px; margin-top: 16px; margin-bottom: 8px; font-weight: 700; border-bottom: 1px solid rgba(255,255,255,0.08); padding-bottom: 4px;'>\1</h2>", text, flags=re.MULTILINE)
    text = re.sub(r"^# (.*?)$", r"<h1 style='color: #f8fafc; font-size: 18px; margin-top: 18px; margin-bottom: 10px; font-weight: 800;'>\1</h1>", text, flags=re.MULTILINE)

    # Bold and Italic
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong style='color: #ffffff; font-weight: 600;'>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em style='color: #cbd5e1;'>\1</em>", text)

    # Bullet lists
    lines = text.split("\n")
    in_list = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("- ") or line.strip().startswith("* "):
            content = line.strip()[2:]
            if not in_list:
                new_lines.append("<ul style='margin: 6px 0; padding-left: 20px; line-height: 1.5; color: #e2e8f0;'>")
                in_list = True
            new_lines.append(f"<li style='margin-bottom: 4px;'>{content}</li>")
        else:
            if in_list:
                new_lines.append("</ul>")
                in_list = False
            new_lines.append(line)
    if in_list:
        new_lines.append("</ul>")
    text = "\n".join(new_lines)

    # Paragraphs / Linebreaks
    text = text.replace("\n\n", "<br/><br/>")

    return f"<div style='color: #e2e8f0; font-size: 13px; line-height: 1.6;'>{text}</div>"
