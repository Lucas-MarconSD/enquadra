# Photo Batch Pro

Aplicação desktop em **Python + PySide6 (Qt 6)** para **organização, preparação, diagramação de páginas para impressão e exportação de fotos em lote**, com edição não-destrutiva e análise de composição via OpenCV.

## Para que serve

Projetado para acelerar o fluxo de trabalho de fotografia e preparação para laboratório/impressão:

- **Sessões isoladas por pasta:** abre pastas de trabalho mantendo catálogos SQLite independentes (modo WAL) e sessões recentes, sem mover ou alterar os arquivos originais.
- **Galeria virtualizada e cache:** carrega milhares de fotos sob demanda por paginação no SQLite, com geração de miniaturas em segundo plano e cache local por hash SHA-256 (invalidado automaticamente quando o arquivo muda).
- **Verificação de qualidade para impressão:** calcula a resolução necessária em pixels a partir do tamanho físico (`10x15 cm`, `13x18 cm`, `15x21 cm`, `20x30 cm`, `3x4`, `A4`, `A3`, `A3+` ou medidas personalizadas) e do DPI configurado, sinalizando imagens ideais, de atenção ou críticas.
- **Edição não-destrutiva e Enquadra (enquadramento inteligente):**
  - Armazena ajustes de brilho, contraste, saturação, rotação e recorte em estado JSON no catálogo (`ImageState`), sem modificar os arquivos originais.
  - Detecta rostos frontais/de perfil, olhos (`OpenCV Haar Cascades`) e regiões de saliência (`SubjectDetector`) respeitando orientação EXIF, calculando um recorte que preserva cabeças, grupos e composições deslocadas lateralmente.
  - Pré-visualização com alternância entre **Enquadramento (Original)** (caixa interativa travada na proporção alvo para ajuste manual individual) e **Resultado Final**, protegendo ajustes manuais contra sobrescrita em lote.
- **Editor visual de layout (diagramação):** organiza múltiplas fotos em folhas (`A4`, `A3`, `Carta`) com margens, espaçamento, geração automática de grade ou posicionamento manual de slots, além de presets reutilizáveis em JSON.
- **Exportação em lote em segundo plano:** redimensiona para a dimensão física configurada (`cm` + `DPI`), grava metadados de DPI e perfil ICC, suporta `JPEG`, `PNG` e `TIFF` com barra de progresso, ETA, sanitização de nomes e proteção contra sobrescrita de originais.

## Estrutura do projeto

```text
PhotoBatchPro/
├── main.py              # Ponto de entrada e configuração de logging
├── app.py               # Inicialização dos serviços e janela principal
├── config/              # Constantes e configurações (dados/logs em %APPDATA%)
├── core/
│   ├── catalog/         # Banco SQLite e repositório de imagens
│   ├── image_engine/    # Cache, pipeline de renderização, plugins e visão (OpenCV)
│   ├── layout_engine/   # Presets, cálculo de slots e composição de páginas
│   ├── layout_editor_app/
│   ├── models/          # Estado não-destrutivo das imagens (ImageState)
│   └── session/         # Gerenciamento e persistência de sessões
├── models/              # Modelos de domínio (ImageItem)
├── ui/                  # Interface PySide6, galeria virtualizada e editor de layout
├── workers/             # Workers assíncronos (scanner, preview, visão, exportação)
├── utils/               # Logging rotativo, tratamento global de erros e segurança de caminhos
└── tests/               # Testes automatizados (pytest)
```

## Requisitos e execução

Requer **Python 3.10+** (testado em Python 3.14).

```powershell
# 1. Criar e ativar o ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Iniciar a aplicação
python main.py
```

Logs, cache de miniaturas, bancos de catálogo e presets do usuário são gravados fora da pasta do código-fonte (em `%APPDATA%\Photo Batch Pro` no Windows).

## Testes e verificação de segurança

```powershell
pip install -r requirements-dev.txt
pytest -v
pip-audit -r requirements.txt
bandit -r config core models processors services ui utils workers app.py main.py
```

## Autor e Créditos

Desenvolvido por **Lucas Marcon** ([@Lucas-MarconSD](https://github.com/Lucas-MarconSD)).

### Referências e ativos de terceiros
- **[PhotoQt](https://photoqt.org/)** — inspiração arquitetural para a camada de plugins de decodificação de imagens (`ImageDecoder` / `PluginManager` / `QtImageDecoder`).
- **[Lucide Icons](https://lucide.dev/)** — ícones SVG utilizados na interface (`assets/icons/`, licença ISC).
- **[Inter Font](https://rsms.me/inter/)** — família tipográfica incluída em `assets/fonts/` (licença SIL Open Font License 1.1).
- **[PySide6](https://doc.qt.io/qtforpython-6/)**, **[Pillow](https://python-pillow.org/)**, **[OpenCV](https://opencv.org/)**, **[NumPy](https://numpy.org/)** e **[QtAwesome](https://github.com/spyder-ide/qtawesome)** — bibliotecas base para interface gráfica, manipulação de imagem e visão computacional.

## Licença

Este projeto é distribuído sob a licença **MIT**. Consulte o arquivo [LICENSE](LICENSE) para mais detalhes. Os ativos e bibliotecas de terceiros listados acima permanecem regidos por suas respectivas licenças.

