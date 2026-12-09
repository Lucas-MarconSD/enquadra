import os
import sys

class ResourceManager:
    """
    Centralized resource manager for locating static assets.
    Compatible with PyInstaller MEIPASS.
    """
    @staticmethod
    def get_base_dir() -> str:
        """Returns the base directory of the application."""
        if hasattr(sys, '_MEIPASS'):
            return sys._MEIPASS
        # Assuming core/ui/resource_manager.py, base dir is two levels up
        return os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

    @staticmethod
    def get_asset_path(*paths: str) -> str:
        """Returns the absolute path to an asset."""
        return os.path.join(ResourceManager.get_base_dir(), "assets", *paths)

    @staticmethod
    def get_icon_path(icon_name: str) -> str:
        """Returns the path to an icon. Supports lucide subfolder."""
        # Try lucide folder first
        lucide_path = ResourceManager.get_asset_path("icons", "lucide", icon_name)
        if os.path.exists(lucide_path):
            return lucide_path
            
        # Fallback to root icons folder
        return ResourceManager.get_asset_path("icons", icon_name)

    @staticmethod
    def get_font_path(font_name: str) -> str:
        """Returns the path to a font."""
        return ResourceManager.get_asset_path("fonts", font_name)
        
    @staticmethod
    def get_style_path(style_name: str) -> str:
        """Returns the path to a stylesheet."""
        return ResourceManager.get_asset_path("styles", style_name)
