"""Sleek Dark Theme and Design System for Obsidian Agent."""

from __future__ import annotations
import re
import html


class GlanceTheme:
    """Color palette and design tokens."""
    BG_DARK = "#0a0a0f"  # Main background
    BG_CARD = "#111116"  # Card background
    BG_SURFACE = "#161822"
    BG_HOVER = "#1c1c24"
    
    BORDER_LIGHT = "rgba(255, 255, 255, 0.08)"
    BORDER_ACCENT = "rgba(124, 58, 237, 0.4)"
    
    ACCENT_PRIMARY = "#7c3aed"
    ACCENT_SECONDARY = "#6366f1"
    
    TEXT_PRIMARY = "#f8fafc"
    TEXT_SECONDARY = "#cbd5e1"
    TEXT_MUTED = "#94a3b8"
    
    SUCCESS = "#10b981"
    WARNING = "#f59e0b"
    DANGER = "#ef4444"


MAIN_STYLESHEET = """
QWidget {
    color: #f8fafc;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #0a0a0f;
}

QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 6px;
    margin: 0px;
    border-radius: 3px;
}

QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.15);
    min-height: 20px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 0.3);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: #111116;
    border-radius: 8px;
}

QTabBar::tab {
    background: #161822;
    color: #94a3b8;
    padding: 8px 16px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: bold;
    font-size: 12px;
}

QTabBar::tab:selected {
    background: #111116;
    color: #7c3aed;
    border-top: 2px solid #7c3aed;
}

QTabBar::tab:hover:!selected {
    background: #1c1c24;
    color: #f8fafc;
}

/* Input Fields */
QLineEdit, QTextEdit, QPlainTextEdit {
    background-color: #0a0a0f;
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 6px;
    padding: 8px 12px;
    selection-background-color: #7c3aed;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #7c3aed;
}

/* Dropdown */
QComboBox {
    background-color: #111116;
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 6px;
    padding: 6px 12px;
}

QComboBox:focus {
    border: 1px solid #7c3aed;
}

QComboBox QAbstractItemView {
    background-color: #111116;
    color: #f8fafc;
    selection-background-color: #7c3aed;
    border: 1px solid rgba(255, 255, 255, 0.1);
}

/* Push Buttons */
QPushButton {
    background: #7c3aed;
    color: #ffffff;
    font-weight: 600;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
}

QPushButton:hover {
    background: #6366f1;
}

QPushButton:pressed {
    background: #4f46e5;
}

QPushButton:disabled {
    background: #1c1c24;
    color: #64748b;
}

QPushButton#secondaryBtn {
    background: #161822;
    color: #e2e8f0;
    border: 1px solid rgba(255, 255, 255, 0.1);
}

QPushButton#secondaryBtn:hover {
    background: #1c1c24;
    border: 1px solid rgba(255, 255, 255, 0.2);
}

QPushButton#iconBtn {
    background: transparent;
    border: none;
    padding: 4px;
    border-radius: 4px;
}

QPushButton#iconBtn:hover {
    background: rgba(255, 255, 255, 0.1);
}
"""


def render_markdown_to_html(md_text: str) -> str:
    """Converts Markdown formatted response into styled HTML for QTextBrowser."""
    if not md_text:
        return ""

    text = md_text

    # Code blocks with syntax mock coloring for context block (simple heuristic)
    def _code_repl(m):
        code = m.group(2).strip()
        
        # Simple highlighting replacements
        code = html.escape(code)
        
        # very basic JS/TS highlighting mimicking the screenshot
        code = re.sub(r'\b(const|let|var|return)\b', r'<span style="color: #60a5fa;">\1</span>', code)
        code = re.sub(r'\b(state|action|payload)\b', r'<span style="color: #c084fc;">\1</span>', code)
        code = re.sub(r'\b(metadata|timestamp)\b', r'<span style="color: #fcd34d;">\1</span>', code)
        
        return f"""
        <div style="background-color: #0a0a0f; border: 1px solid rgba(255,255,255,0.08); margin: 6px 0; border-radius: 8px; overflow: hidden;">
            <pre style="margin: 0; padding: 16px; color: #e2e8f0; font-family: 'Consolas', 'Courier New', monospace; font-size: 12px; white-space: pre-wrap; line-height: 1.5;">{code}</pre>
        </div>
        """
    text = re.sub(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)```", _code_repl, text)

    # Inline code `code`
    text = re.sub(r"`([^`]+)`", r"<code style='color: #a78bfa; font-family: \"Consolas\", monospace; font-size: 13px;'>\1</code>", text)

    # Headers
    text = re.sub(r"^### (.*?)$", r"<h3 style='color: #f8fafc; font-size: 14px; margin-top: 14px; margin-bottom: 6px; font-weight: 600;'>\1</h3>", text, flags=re.MULTILINE)
    text = re.sub(r"^## (.*?)$", r"<h2 style='color: #f8fafc; font-size: 16px; margin-top: 16px; margin-bottom: 8px; font-weight: bold;'>\1</h2>", text, flags=re.MULTILINE)
    text = re.sub(r"^# (.*?)$", r"<h1 style='color: #f8fafc; font-size: 18px; margin-top: 18px; margin-bottom: 10px; font-weight: bold;'>\1</h1>", text, flags=re.MULTILINE)

    # Bold and Italic
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong style='color: #f8fafc; font-weight: bold;'>\1</strong>", text)
    text = re.sub(r"\*([^*]+)\*", r"<em style='color: #cbd5e1;'>\1</em>", text)
    
    # Custom span tag replacement for Performance Note (Screenshot matches)
    text = re.sub(r"Performance Note:", r"<span style='color: #10b981; font-weight: 500;'>Performance Note:</span>", text)

    # Bullet lists
    lines = text.split("\n")
    in_list = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("- ") or line.strip().startswith("* "):
            content = line.strip()[2:]
            if not in_list:
                new_lines.append("<ul style='margin: 6px 0; padding-left: 20px; line-height: 1.6; color: #94a3b8;'>")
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

    return f"<div style='color: #94a3b8; font-size: 13px; font-family: \"Inter\", \"Segoe UI\", sans-serif; line-height: 1.6;'>{text}</div>"
