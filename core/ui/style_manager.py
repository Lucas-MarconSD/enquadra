from PySide6.QtWidgets import QWidget
from core.ui.color_palette import ColorPalette
from core.ui.design_tokens import Tokens

class StyleManager:
    """
    Applies dynamic styling to components, completely replacing setStyleSheet inline calls.
    """
    
    @staticmethod
    def apply_dialog(widget: QWidget):
        widget.setObjectName("CustomDialog")
        # Ensure we set properties instead of inline styles if needed, 
        # or rely completely on ThemeManager QSS.
        # But some dialogs might not have object names set.
        widget.setStyleSheet(f"background-color: {ColorPalette.Background.PRIMARY}; color: {ColorPalette.Text.PRIMARY};")

    @staticmethod
    def apply_button(button: QWidget, variant="primary"):
        if variant == "primary":
            button.setObjectName("BtnPrimary")
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {ColorPalette.Accent.BASE};
                    color: {ColorPalette.Text.ON_PRIMARY};
                    border: none;
                    border-radius: {Tokens.BorderRadius.BASE};
                    padding: 8px 12px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    background-color: {ColorPalette.Accent.HOVER};
                }}
            """)
        elif variant == "danger":
            button.setObjectName("BtnDanger")
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {ColorPalette.Status.DANGER};
                    color: {ColorPalette.Text.ON_PRIMARY};
                    border: none;
                    border-radius: {Tokens.BorderRadius.BASE};
                    padding: 4px 12px;
                    font-weight: bold;
                }}
            """)
        elif variant == "ghost":
            button.setObjectName("BtnGhost")
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {ColorPalette.Text.PRIMARY};
                    border: none;
                    font-size: 24px;
                }}
                QPushButton:hover {{
                    color: {ColorPalette.Accent.BASE};
                }}
            """)

    @staticmethod
    def apply_thumbnail_selection(label: QWidget, selected: bool, color: str = None):
        """Used in ImageItemWidget"""
        border_color = color if color else ColorPalette.Accent.BASE
        border_style = f"border: 2px solid {border_color};" if selected else "border: none;"
        
        label.setStyleSheet(f"""
            background-color: {ColorPalette.Background.PRIMARY};
            border-radius: {Tokens.BorderRadius.BASE};
            {border_style}
        """)

    @staticmethod
    def apply_thumbnail_default(label: QWidget):
        label.setStyleSheet(f"background-color: {ColorPalette.Background.PRIMARY}; border-radius: {Tokens.BorderRadius.BASE}; border: none;")

    @staticmethod
    def apply_thumbnail_checkbox(checkbox: QWidget):
        checkbox.setStyleSheet(f"""
            QCheckBox {{
                background-color: transparent;
            }}
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 100);
                background-color: rgba(0, 0, 0, 50);
            }}
            QCheckBox::indicator:hover {{
                border: 1px solid rgba(255, 255, 255, 200);
                background-color: rgba(0, 0, 0, 100);
            }}
            QCheckBox::indicator:checked {{
                background-color: {ColorPalette.Accent.BASE};
                border: 1px solid {ColorPalette.Accent.BASE};
                image: none;
            }}
        """)

    @staticmethod
    def apply_thumbnail_dimension(label: QWidget):
        label.setStyleSheet(f"color: {ColorPalette.Text.SECONDARY}; background-color: rgba(0, 0, 0, 150); border-radius: 2px; padding: 2px;")

    @staticmethod
    def apply_toolbar(toolbar: QWidget):
        toolbar.setObjectName("TopToolbar")
        toolbar.setFixedHeight(Tokens.Sizes.TOOLBAR_HEIGHT)

    @staticmethod
    def apply_error_text(label: QWidget):
        label.setStyleSheet(f"color: {ColorPalette.Status.DANGER};")

    @staticmethod
    def apply_progress_bar(bar: QWidget):
        bar.setStyleSheet(f"""
            QProgressBar {{
                border: 1px solid {ColorPalette.Border.DEFAULT};
                border-radius: {Tokens.BorderRadius.BASE};
                text-align: center;
                color: {ColorPalette.Text.PRIMARY};
                background-color: {ColorPalette.Background.SECONDARY};
            }}
            QProgressBar::chunk {{
                background-color: {ColorPalette.Accent.BASE};
                width: 20px;
            }}
        """)
