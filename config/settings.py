"""
Photo Batch Pro
================

Configurações: Define as configurações e ajustes padrão da aplicação.

Este arquivo oferece um local para configurar valores padrão, que
posteriormente podem ser expostos em um diálogo de preferências e
salvos/carregados.
"""
import os

from config import constants

# Janela Principal
DEFAULT_WINDOW_WIDTH: int = 1280
DEFAULT_WINDOW_HEIGHT: int = 800
MIN_WINDOW_WIDTH: int = 1024
MIN_WINDOW_HEIGHT: int = 768

# Pasta de dados do usuário (a mesma usada por app.py para catálogo/cache/sessões).
APP_DATA_DIR: str = os.path.join(
    os.getenv("APPDATA", os.path.expanduser("~")), constants.APP_NAME
)

# Registro de Logs
# Os logs ficam FORA da pasta do projeto (contêm caminhos e nomes de arquivos
# pessoais) para que nunca sejam versionados/publicados por engano.
LOG_LEVEL: str = "INFO"
LOG_FILE_PATH: str = os.path.join(APP_DATA_DIR, "logs", "app.log")
LOG_MAX_BYTES: int = 10 * 1024 * 1024  # 10 MB
LOG_BACKUP_COUNT: int = 5
