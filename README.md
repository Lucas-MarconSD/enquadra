# Enquadra

Aplicação desktop profissional em **Python + PySide6 (Qt 6)** para **organização de sessões fotográficas, análise de qualidade para impressão, enquadramento inteligente não destrutivo, diagramação de páginas e exportação em lote**.

## Para que serve

Projetado para acelerar o fluxo de trabalho de estúdios e laboratórios fotográficos com grandes lotes de imagens:

- **Sessões isoladas por pasta:** abre pastas de trabalho mantendo catálogos SQLite independentes (modo WAL) e histórico de sessões recentes, sem mover ou alterar os arquivos originais.
- **Galeria virtualizada de alta escala:** usa `QListView` + `QAbstractListModel` + `QStyledItemDelegate` (`PhotoCardDelegate`) com paginação progressiva no SQLite, carregamento assíncrono em `QThreadPool`, modos Grade e Lista, busca por nome e filtros por qualidade (`Todas`, `Ideais`, `Atenção`, `Críticas`).
- **Inspetor e verificação de qualidade para impressão:** exibe prévia proporcional em folha branca e calcula a resolução necessária e o **DPI efetivo** a partir do tamanho físico (`3 × 4 cm`, `5 × 7 cm`, `10 × 15 cm`, `13 × 18 cm`, `15 × 21 cm`, `20 × 30 cm`, `A4`, `A3`, `A3+` ou medidas personalizadas), orientações (`Auto`, `Retrato`, `Paisagem`) e ajustes de recorte/rotação.
- **Edição não destrutiva e Enquadramento Inteligente:**
  - Armazena ajustes de brilho, contraste, saturação, rotação, espelhamento e recorte em estado JSON no catálogo (`ImageState`), mantendo os originais intactos no disco.
  - Detecta rostos frontais/de perfil, olhos (`OpenCV Haar Cascades`) e regiões salientes (`SubjectDetector`) respeitando orientação EXIF para sugerir enquadramentos sem cortar rostos ou composições deslocadas.
  - Pré-visualização interativa em **Enquadramento (Original)** (caixa com proporção travada para ajuste manual individual) e **Resultado Final**.
- **Diagramação visual de páginas:** organiza múltiplas fotos em folhas (`A4`, `A3`, `Carta`) com margens, espaçamento, geração automática de grade, auto-rotação de fotos com orientação oposta ao slot e presets reutilizáveis em JSON.
- **Exportação em lote segura:** processamento em worker dedicado (`ExportWorker`) com redimensionamento físico (`cm` + `DPI`), perfis ICC, suporte a `JPEG`, `PNG` e `TIFF`, modal com acompanhamento de arquivo atual/ETA, cancelamento seguro e proteção contra sobrescrita de originais.

## Estrutura do projeto

```text
enquadra/
├── main.py              # Ponto de entrada e configuração de logging
├── app.py               # Inicialização dos serviços e janela principal
├── assets/
│   ├── fonts/           # DM Sans e Manrope locais
│   └── icons/lucide/    # Ícones Lucide SVG locais
├── config/              # Constantes e configurações (dados/logs em %APPDATA%)
├── core/
│   ├── catalog/         # Banco SQLite thread-safe e repositório de imagens
│   ├── image_engine/    # Cache, renderização, plugins e visão computacional (OpenCV)
│   ├── image_quality/   # Formatos físicos (cm/DPI) e análise de qualidade
│   ├── layout_engine/   # Presets, cálculo de slots e composição de páginas
│   ├── layout_editor_app/
│   ├── models/          # Estado não destrutivo das imagens (ImageState)
│   ├── session/         # Gerenciamento e persistência de sessões
│   └── ui/              # ThemeManager, FontManager e IconManager (SVG)
├── models/              # Modelos de domínio (ImageItem)
├── ui/                  # Interface PySide6 (theme, components, models, panels, dialogs, layout_editor)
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
- **[Lucide Icons](https://lucide.dev/)** — ícones SVG utilizados na interface (`assets/icons/lucide/`, licença ISC).
- **[DM Sans](https://fonts.google.com/specimen/DM+Sans) e [Manrope](https://fonts.google.com/specimen/Manrope)** — famílias tipográficas incluídas em `assets/fonts/` (licença SIL Open Font License 1.1).
- **[PySide6](https://doc.qt.io/qtforpython-6/)**, **[Pillow](https://python-pillow.org/)**, **[OpenCV](https://opencv.org/)**, **[NumPy](https://numpy.org/)** e **[QtAwesome](https://github.com/spyder-ide/qtawesome)** — bibliotecas base para interface gráfica, manipulação de imagem e visão computacional.

## Licença

Este projeto é distribuído sob a licença **MIT**. Consulte o arquivo [LICENSE](LICENSE) para mais detalhes. Os ativos e bibliotecas de terceiros listados acima permanecem regidos por suas respectivas licenças.

