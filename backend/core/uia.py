"""Windows UIAutomation (UIA) Context Extractor for Glance.

Extracts structured accessibility DOM tree info (control type, name, value,
bounding box, parent container) for the element directly under the cursor.
"""

from __future__ import annotations

import time
from typing import Optional, Dict, Any, Tuple


class UIAutomationHelper:
    """Helper for reading Windows UI Automation accessibility elements."""

    _uia_available: Optional[bool] = None

    @classmethod
    def is_available(cls) -> bool:
        if cls._uia_available is not None:
            return cls._uia_available
        try:
            import uiautomation as uia  # type: ignore
            cls._uia_available = True
            return True
        except Exception:
            cls._uia_available = False
            return False

    @classmethod
    def get_element_under_cursor(cls) -> Dict[str, Any]:
        """Inspects the Windows accessibility element directly beneath the mouse cursor."""
        if not cls.is_available():
            return {}

        try:
            import uiautomation as uia  # type: ignore
            
            # Fast query for element directly under cursor
            ctrl = uia.ControlFromCursor()
            if not ctrl:
                return {}

            name = ctrl.Name or ""
            ctype = ctrl.ControlTypeName or ""
            class_name = ctrl.ClassName or ""
            
            # Bounding rectangle (left, top, right, bottom)
            rect = ctrl.BoundingRectangle
            rect_tuple = (rect.left, rect.top, rect.right, rect.bottom) if rect else (0, 0, 0, 0)

            # Check value or text pattern if applicable
            value = ""
            try:
                val_pattern = ctrl.GetValuePattern()
                if val_pattern:
                    value = val_pattern.Value or ""
            except Exception:
                pass

            # Query parent container name
            parent_name = ""
            try:
                parent = ctrl.GetParentControl()
                if parent:
                    parent_name = parent.Name or ""
            except Exception:
                pass

            summary_parts = []
            if name:
                summary_parts.append(f"Target Element: '{name}'")
            if ctype and ctype != "PaneControl":
                summary_parts.append(f"Type: {ctype.replace('Control', '')}")
            if parent_name and parent_name != name:
                summary_parts.append(f"Inside: '{parent_name}'")

            return {
                "name": name,
                "control_type": ctype,
                "class_name": class_name,
                "value": value,
                "bounding_rect": rect_tuple,
                "parent_name": parent_name,
                "summary": " | ".join(summary_parts) if summary_parts else "",
            }
        except Exception as e:
            # Fall back silently if UIA fails on elevated window
            return {}
