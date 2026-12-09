from dataclasses import dataclass
from PIL import Image

@dataclass
class PipelineResult:
    """
    Um contêiner de dados para o resultado do pipeline de processamento de imagem.
    
    Atributos:
        source_path (str): O caminho do arquivo original.
        final_image (Image.Image): O objeto de imagem do Pillow processado.
    """
    source_path: str
    final_image: Image.Image
