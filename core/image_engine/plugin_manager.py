import os
import importlib
import pkgutil
import inspect
import logging
from typing import Dict, List, Optional

from core.image_engine.image_decoder import ImageDecoder

logger = logging.getLogger(__name__)


class PluginManager:
    """
    Singleton que gerencia a descoberta, registro e roteamento automático de 
    ImageDecoders (plugins) no Photo Batch Pro. 
    Inspirado na arquitetura do PhotoQt.
    """
    
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(PluginManager, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        self._decoders: List[ImageDecoder] = []
        self._extension_map: Dict[str, ImageDecoder] = {}
        self._mimetype_map: Dict[str, ImageDecoder] = {}
        
        self.discover_plugins()
        self._initialized = True

    def discover_plugins(self) -> None:
        """
        Varre a pasta `plugins/` e registra automaticamente qualquer classe
        que herde de `ImageDecoder`.
        """
        # Garante que o pacote de plugins existe
        try:
            import core.image_engine.plugins
        except ImportError:
            logger.warning("Diretório de plugins não encontrado ou sem __init__.py.")
            return

        plugins_package = core.image_engine.plugins
        package_dir = os.path.dirname(plugins_package.__file__)

        # Itera sobre todos os módulos dentro de core.image_engine.plugins
        for _, module_name, is_pkg in pkgutil.iter_modules([package_dir]):
            if is_pkg:
                continue
                
            full_module_name = f"{plugins_package.__name__}.{module_name}"
            try:
                module = importlib.import_module(full_module_name)
                
                # Procura por classes que implementem a interface ImageDecoder
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    # Ignorar a própria classe base e outras classes não relacionadas
                    if issubclass(obj, ImageDecoder) and obj is not ImageDecoder:
                        # Instancia o plugin
                        plugin_instance = obj()
                        self.register_plugin(plugin_instance)
            except Exception as e:
                # Captura erros de importação/inicialização sem engolir KeyboardInterrupt/SystemExit
                logger.error(f"Falha ao carregar plugin module {module_name}: {e}")

    def register_plugin(self, plugin: ImageDecoder) -> None:
        """Registra um plugin instanciado e atualiza os mapas de roteamento."""
        self._decoders.append(plugin)
        
        for ext in plugin.supported_extensions:
            ext_lower = ext.lower()
            if ext_lower not in self._extension_map:
                self._extension_map[ext_lower] = plugin
                
        for mime in plugin.supported_mimetypes:
            mime_lower = mime.lower()
            if mime_lower not in self._mimetype_map:
                self._mimetype_map[mime_lower] = plugin
                
        logger.info(f"Image Engine: Plugin '{plugin.name}' registrado com sucesso.")

    def get_decoder_for_extension(self, extension: str) -> Optional[ImageDecoder]:
        """
        Retorna o decoder apropriado para a extensão dada, ou None.
        (Equivalente ao primeiro loop do PQCImageHandler).
        """
        ext = extension.lower()
        if ext.startswith('.'):
            ext = ext[1:]
        return self._extension_map.get(ext)

    def get_decoder_for_mimetype(self, mimetype: str) -> Optional[ImageDecoder]:
        """
        Retorna o decoder apropriado para o mimetype dado, ou None.
        (Equivalente ao segundo loop fallback do PQCImageHandler).
        """
        return self._mimetype_map.get(mimetype.lower())

    @property
    def loaded_plugins(self) -> List[str]:
        """Retorna os nomes de todos os plugins atualmente carregados."""
        return [p.name for p in self._decoders]
