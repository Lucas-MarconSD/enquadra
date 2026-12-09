"""
Centralized Color Palette for Photo Batch Pro.
"""

class ColorPalette:
    class Background:
        PRIMARY = "#18181A"      # Main windows, central areas
        SECONDARY = "#1E1E1E"    # Sidebars, grid backgrounds
        TERTIARY = "#252526"     # Toolbars, right panels, tabs

    class Border:
        DEFAULT = "#333333"      # Divisórias comuns
        FOCUS = "#0A84FF"        # Inputs focados
        LIGHT = "#3C3C3C"        # Inputs e bordas leves

    class Text:
        PRIMARY = "#E0E0E0"
        SECONDARY = "#AAAAAA"
        DISABLED = "#555555"
        ON_PRIMARY = "#FFFFFF"   # Text on Accent or primary buttons

    class Accent:
        BASE = "#0A84FF"         # Azul principal (Lightroom/Capture One)
        HOVER = "#1A94FF"        # Botões hover
        TRANSPARENT_10 = "rgba(10, 132, 255, 0.1)" # Fundo botão ativo
        TRANSPARENT_20 = "rgba(10, 132, 255, 0.2)" # Hover botão ativo

    class Status:
        SUCCESS = "#27AE60"
        WARNING = "#F39C12"
        DANGER = "#E74C3C"       # Error red
        INFO = "#0A84FF"

    class Action:
        HOVER = "#2A2A2B"        # Hover generico de listas
        HOVER_LIGHT = "#3C3C3C"  # Hover de botões escuros
        SELECTED = "#2A2A2B"     # Background de item selecionado
