import logging
from PySide6.QtGui import QIcon
import qtawesome as qta
from core.ui.resource_manager import ResourceManager
import os

logger = logging.getLogger(__name__)

class IconManager:
    """
    Centralized Icon Manager.
    Resolves icons by looking into local assets first, then falling back to qtawesome.
    Format: "folder-open" -> looks for assets/icons/folder-open.svg, else uses qtawesome.
    """
    _cache = {}

    @staticmethod
    def icon(name: str, color: str = None) -> QIcon:
        """
        Retrieves an icon. 
        If color is provided, it attempts to recolor it (mainly supported by qtawesome).
        """
        cache_key = f"{name}_{color}"
        if cache_key in IconManager._cache:
            return IconManager._cache[cache_key]

        # 1. Try local SVG
        svg_name = f"{name}.svg" if not name.endswith(".svg") else name
        local_path = ResourceManager.get_icon_path(svg_name)
        
        if os.path.exists(local_path):
            icon = QIcon(local_path)
            if icon.isNull():
                logger.error(f"IconManager: QIcon loaded but is null for path {local_path}")
            else:
                logger.info(f"IconManager: Loaded SVG from {local_path}")
            IconManager._cache[cache_key] = icon
            return icon
            
        logger.warning(f"IconManager: Local SVG not found at {local_path}, falling back to qtawesome")
        # 2. Try qtawesome
        # We can map some common lucide names to fontawesome if needed, or just let the caller pass the qta prefix.
        try:
            # If the user asks for 'crop', maybe qta has it
            qta_name = name
            if not '.' in name:
                # Default to FontAwesome Solid if no prefix is given
                qta_name = f"fa5s.{name}"
                
            if color:
                icon = qta.icon(qta_name, color=color)
            else:
                icon = qta.icon(qta_name, color='#CCCCCC') # Default to light gray
                
            IconManager._cache[cache_key] = icon
            return icon
        except Exception as e:
            logger.warning(f"Could not load icon: {name} - {e}")
            return QIcon()
