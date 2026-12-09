"""Style helpers aligned with Enquadra palette for legacy and auxiliary dialogs."""
from PySide6.QtWidgets import QWidget

from core.ui.color_palette import ColorPalette


class StyleManager:
    @staticmethod
    def apply_dialog(widget: QWidget):
        widget.setObjectName("CustomDialog")
        widget.setStyleSheet(
            f"background-color: {ColorPalette.Background.DARK_NAV}; color: {ColorPalette.Text.ON_PRIMARY};"
        )

    @staticmethod
    def apply_button(button: QWidget, variant: str = "primary"):
        if variant == "primary":
            button.setObjectName("PrimaryButton")
        elif variant == "danger":
            button.setObjectName("PrimaryButton")
            button.setProperty("danger", "true")
            button.style().unpolish(button)
            button.style().polish(button)
        elif variant == "ghost":
            button.setObjectName("BtnGhost")
            button.setStyleSheet(
                f"""
                QPushButton {{
                    background-color: transparent;
                    color: {ColorPalette.Text.ON_PRIMARY};
                    border: none;
                    font-size: 20px;
                }}
                QPushButton:hover {{
                    color: {ColorPalette.Accent.LIME};
                }}
                """
            )

    @staticmethod
    def apply_thumbnail_selection(label: QWidget, selected: bool, color: str | None = None):
        border_color = color if color else ColorPalette.Accent.CONFIRM
        border_style = f"border: 2px solid {border_color};" if selected else "border: none;"
        label.setStyleSheet(
            f"background-color: #EDF0EE; border-radius: 9px; {border_style}"
        )

    @staticmethod
    def apply_thumbnail_default(label: QWidget):
        label.setStyleSheet("background-color: #EDF0EE; border-radius: 9px; border: none;")

    @staticmethod
    def apply_thumbnail_checkbox(checkbox: QWidget):
        checkbox.setStyleSheet(
            f"""
            QCheckBox {{ background-color: transparent; }}
            QCheckBox::indicator {{
                width: 16px; height: 16px; border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 160);
                background-color: rgba(17, 46, 37, 130);
            }}
            QCheckBox::indicator:checked {{
                background-color: {ColorPalette.Accent.CONFIRM};
                border: 1px solid {ColorPalette.Accent.CONFIRM};
            }}
            """
        )

    @staticmethod
    def apply_thumbnail_dimension(label: QWidget):
        label.setStyleSheet(
            "color: #FFFFFF; background-color: rgba(17, 46, 37, 175); border-radius: 4px; padding: 2px 5px;"
        )

    @staticmethod
    def apply_toolbar(toolbar: QWidget):
        toolbar.setObjectName("TopToolbar")

    @staticmethod
    def apply_error_text(label: QWidget):
        label.setStyleSheet("color: #A3332D;")

    @staticmethod
    def apply_progress_bar(bar: QWidget):
        bar.setStyleSheet(
            f"""
            QProgressBar {{
                border: 1px solid {ColorPalette.Border.DEFAULT};
                border-radius: 4px;
                text-align: center;
                color: {ColorPalette.Text.PRIMARY};
                background-color: {ColorPalette.Background.SECONDARY};
            }}
            QProgressBar::chunk {{
                background-color: {ColorPalette.Accent.CONFIRM};
            }}
            """
        )
