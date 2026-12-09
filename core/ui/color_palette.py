"""Centralized Color Palette compatibility layer backed by Enquadra Colors."""
from ui.theme.colors import Colors


class ColorPalette:
    class Background:
        PRIMARY = Colors.BG_CENTRAL
        SECONDARY = Colors.BG_GENERAL
        TERTIARY = Colors.BG_PANEL
        DARK_NAV = Colors.NAV_BG

    class Border:
        DEFAULT = Colors.BORDER_MAIN
        FOCUS = Colors.PRIMARY
        LIGHT = Colors.BORDER_SOFT

    class Text:
        PRIMARY = Colors.TEXT_PRIMARY
        SECONDARY = Colors.TEXT_SECONDARY
        MUTED = Colors.TEXT_MUTED
        DISABLED = Colors.TEXT_DISABLED
        ON_PRIMARY = Colors.BG_PANEL

    class Accent:
        BASE = Colors.PRIMARY
        HOVER = Colors.HOVER_GREEN
        CONFIRM = Colors.CONFIRM_GREEN
        LIME = Colors.LIME
        MINT = Colors.MINT
        TRANSPARENT_10 = "rgba(23, 63, 50, 0.10)"
        TRANSPARENT_20 = "rgba(23, 63, 50, 0.18)"

    class Status:
        SUCCESS = Colors.CONFIRM_GREEN
        IDEAL = Colors.QUALITY_IDEAL
        WARNING = Colors.QUALITY_ATTENTION
        DANGER = Colors.QUALITY_CRITICAL
        INFO = Colors.MEDIUM_GREEN

    class Action:
        HOVER = Colors.BG_PILL
        HOVER_LIGHT = Colors.BG_SECONDARY
        SELECTED = Colors.MINT
