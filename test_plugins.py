import sys
import logging
from PySide6.QtGui import QGuiApplication
from core.image_engine.plugin_manager import PluginManager

logging.basicConfig(level=logging.DEBUG)

def test_plugin_discovery():
    app = QGuiApplication(sys.argv)
    
    manager = PluginManager()
    
    print("\n--- TEST: Auto-Discovery ---")
    print(f"Loaded plugins: {manager.loaded_plugins}")
    
    assert "QtDecoder" in manager.loaded_plugins, "QtDecoder was not discovered!"
    
    print("\n--- TEST: Routing ---")
    jpg_decoder = manager.get_decoder_for_extension("jpg")
    print(f"Decoder for JPG: {jpg_decoder.name if jpg_decoder else 'None'}")
    assert jpg_decoder is not None, "Failed to route JPG extension"
    
    mime_decoder = manager.get_decoder_for_mimetype("image/png")
    print(f"Decoder for image/png: {mime_decoder.name if mime_decoder else 'None'}")
    assert mime_decoder is not None, "Failed to route image/png mimetype"
    
    print("\nSUCCESS: All Phase 1 architecture tests passed.")

if __name__ == "__main__":
    test_plugin_discovery()
