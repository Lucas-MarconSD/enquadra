"""
Enquadra Design System — Paleta de Cores
=========================================

Paleta oficial minimalista em tons de verde-floresta e neutros claros,
projetada para não competir visualmente com as fotografias.
Evita preto puro (#000000), usando verde muito escuro (#112E25) e #18251F.
"""


class Colors:
    # Verdes da marca e navegação
    NAV_BG = "#112E25"
    PRIMARY = "#173F32"
    HOVER_GREEN = "#225440"
    ACTIVE_GREEN = "#244A3E"
    CONFIRM_GREEN = "#247A58"
    MEDIUM_GREEN = "#367B60"
    LIGHT_GREEN = "#75B79C"
    LIME = "#D3E7B3"
    MINT = "#E8F2ED"

    # Navegação lateral (itens sobre verde escuro)
    NAV_TEXT = "#9FB2AA"
    NAV_LABEL = "#718C81"
    NAV_HOVER_BG = "rgba(255, 255, 255, 0.06)"
    NAV_CARD_BG = "rgba(255, 255, 255, 0.04)"
    NAV_CARD_HOVER = "rgba(255, 255, 255, 0.08)"
    NAV_SEPARATOR = "rgba(255, 255, 255, 0.09)"

    # Fundos claros
    BG_CENTRAL = "#FBFCFB"
    BG_GENERAL = "#F5F6F4"
    BG_PANEL = "#FFFFFF"
    BG_SECONDARY = "#F3F5F3"
    BG_PILL = "#EFF2F0"
    BG_BANNER = "#F3F8F1"

    # Textos
    TEXT_PRIMARY = "#18251F"
    TEXT_SECONDARY = "#6D7771"
    TEXT_MUTED = "#89918D"
    TEXT_DISABLED = "#AAB0AC"

    # Bordas
    BORDER_MAIN = "#E4E8E5"
    BORDER_SOFT = "#EDF0EE"
    BORDER_BANNER = "#DFE9D5"

    # Qualidade de impressão
    QUALITY_IDEAL = "#80D39E"
    QUALITY_IDEAL_BG = "#F7FBF8"
    QUALITY_IDEAL_BORDER = "#C8EBD4"
    QUALITY_IDEAL_TEXT = "#1D6849"

    QUALITY_ATTENTION = "#F3BD59"
    QUALITY_ATTENTION_BG = "#FEF9EC"
    QUALITY_ATTENTION_BORDER = "#F6DFA4"
    QUALITY_ATTENTION_TEXT = "#8B5A10"

    QUALITY_CRITICAL = "#EF7A74"
    QUALITY_CRITICAL_BG = "#FEF3F2"
    QUALITY_CRITICAL_BORDER = "#F8C7C4"
    QUALITY_CRITICAL_TEXT = "#A3332D"

    # Overlays translúcidos (sem preto puro)
    OVERLAY_DARK = "rgba(17, 46, 37, 0.68)"
    BACKDROP_MODAL = "rgba(17, 46, 37, 0.48)"
