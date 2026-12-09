import sys
import os

sys.path.insert(0, os.path.abspath('.'))

from core.ui.resource_manager import ResourceManager
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

app = QApplication()
path = ResourceManager.get_icon_path("folder.svg")
print(f"Path: {path}")
print(f"Exists: {os.path.exists(path)}")
icon = QIcon(path)
print(f"IsNull: {icon.isNull()}")
print(f"AvailableSizes: {icon.availableSizes()}")
