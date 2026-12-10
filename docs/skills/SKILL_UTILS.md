# Skill: Utilitários Compartilhados (`utils`)

O pacote `utils/` reúne helpers reutilizáveis para toda a aplicação. Sempre que você precisar de funcionalidade genérica que não pertence a um plugin específico, verifique se já existe um utilitário no `utils/` antes de criar código novo.

> ⚠️ Esta skill é um complemento da regra de documentação e arquitetura: utilitários devem ser centralizados e não duplicados entre plugins.

---

## 🧠 Quando usar `utils`

Use `utils` sempre que precisar de:
- diálogos de sistema (`MessageBox`)
- seleção de arquivos/pastas (`ExplorerUtils`)
- formatação de datas e tamanhos (`FormatUtils`)
- gerenciamento de diretórios de configuração de plugin (`ExplorerUtils.get_plugin_config_dir`)
- criação/edição de JSONs temporários (`JsonUtil`)
- arquivos de projeto `.mtl` (`ProjectUtil`)
- catálogos de extensões e dicionários padronizados (`DictManager`)
- identidade central do software: nome (`StringUtils.APP_NAME`), slug de arquivos (`StringUtils.APP_SLUG`) e ID interno (`StringUtils.APP_ID`)
- cores consistentes para logs, tools e classes (`ColorProvider`)
- metadados de arquivos (`BasicExtractor`)
- extração de markdown de DoclingDocument (`MdManager`)
- logger centralizado via `BaseUtil._get_logger()`
- monitoramento de tempo/ETA de processamento (`ProcessStatisticsUtil`)
- leitura de metadados de arquivos LAS/LAZ (`LasUtil` / `utils.las.LasLayerSource`)
- leitura de CRS e reprojeção de LAS/LAZ (`LasLayerProjection` / `utils.las.LasLayerProjection`)
- bases PÚBLICAS de referência (malhas oficiais lidas OFFLINE — `PublicDataStructureUtil` e `MalhaLookup`)

## 📦 Módulos principais e suas responsabilidades

### `utils.BaseUtil` (Classe Base)

**Toda classe em `utils/` DEVE herdar de `BaseUtil`.**

`BaseUtil` centraliza o método `_get_logger()` que todas as utils usam para logging. Em vez de instanciar `LogUtils` diretamente, use:

```python
from utils.BaseUtil import BaseUtil

class MinhaUtil(BaseUtil):
    @staticmethod
    def meu_metodo(tool_key: str = ToolKey.UNTRACEABLE.value):
        logger = BaseUtil._get_logger(tool_key, "MinhaUtil")
        logger.info("Executando", code="EXEC")
```

**Regras:**
- Todo método público de util DEVE aceitar `tool_key: str = ToolKey.UNTRACEABLE.value` como parâmetro nomeado.
- Use `BaseUtil._get_logger(tool_key, "ClassName")` para obter o logger — nunca instancie `LogUtils` diretamente.

### `utils.ExplorerUtils`

Responsável por todas as interações com `QFileDialog`.

Use quando precisar:
- abrir ou salvar um arquivo
- selecionar uma pasta
- garantir a existência de um diretório
- resolver o diretório inicial para diálogos
- obter o diretório de config de um plugin
- gerar caminhos padrão por categoria de asset

```python
from utils.ExplorerUtils import ExplorerUtils

path = ExplorerUtils.open_file("Selecionar imagem", file_filter="GeoTIFF (*.tif)")
output = ExplorerUtils.save_file("Salvar como", file_filter="JSON (*.json)")
folder = ExplorerUtils.select_directory("Selecionar pasta")
config_dir = ExplorerUtils.get_plugin_config_dir("hotkey")
```

### `utils.MessageBox`

Use sempre `MessageBox` para qualquer diálogo modal. É a única classe permitida para acessar `QMessageBox`.

```python
from utils.MessageBox import MessageBox

MessageBox.show_error("Falha ao carregar arquivo")
MessageBox.show_warning("Campo obrigatório não preenchido")
MessageBox.show_info("Processamento concluído")
if MessageBox.show_question("Deseja salvar as alterações?") == MessageBox.YES:
    salvar()
```

### `utils.JsonUtil`

Use para criar e manipular arquivos JSON temporários. Não escreva JSON temporário com `open()` + `json.dump()` manualmente.

```python
from utils.JsonUtil import JsonUtil

path = JsonUtil.create_temp_json({"key": "value"})
data = JsonUtil.read_json(path)
JsonUtil.update_json(path, {"status": "ok"})
JsonUtil.cleanup_temp_json(path)
```

### `utils.FormatUtils`

Use para formatação de dados padronizada.

```python
from utils.FormatUtils import FormatUtils

size = FormatUtils.format_size(2048)
date = FormatUtils.format_date(time.time())
brasilia = FormatUtils.format_brasilia_date("2026-07-07T00:00:00+00:00")
inteiro = FormatUtils.format_int(1234)          # "1.234"
decimal = FormatUtils.format_decimal(1234.567)  # "1.234,57"
```

`format_int` e `format_decimal` usam o padrão brasileiro (`.` no milhar e `,` no
decimal) — valores não numéricos viram `"0"`/`"0,00"`.

### `utils.ProjectUtil`

Use para criar, carregar ou atualizar arquivos de projeto `.mtl`.

```python
from utils.ProjectUtil import ProjectUtil

info = ProjectUtil.create_project("C:/meu_projeto", "MeuProjeto")
project = ProjectUtil.load_project("C:/meu_projeto/MeuProjeto.mtl")
updated = ProjectUtil.update_last_modified("C:/meu_projeto/MeuProjeto.mtl")
```

Para criar com substituição segura, use:

```python
safe_info = ProjectUtil.create_project_safe("C:/meu_projeto", "MeuProjeto", parent_widget=self)
```

### `utils.DictManager`

Fornece catálogos padronizados de extensões e dicionários usados pelo sistema.

```python
from utils.DictManager import DictManager

all_extensions = DictManager.file_extensions()
```

### `utils.ColorProvider`

Use para cores consistentes em logs, tools, classes e pastas de estrutura.

```python
from utils.ColorProvider import ColorProvider

color = ColorProvider.level_color("INFO")
tool_color = ColorProvider.tool_color("Console")
class_color = ColorProvider.class_color("MainWindow")
folder_color = ColorProvider.folder_color("05_ASA")   # cor única por pasta de estrutura
tone = ColorProvider.shade(folder_color, 0.30)        # tom mais claro (ex: por profundidade)
```

### `utils.BasicExtractor`

Extrai metadados básicos de arquivos (nome, tamanho, datas, etc).

```python
from utils.basic_extractor import BasicExtractor

props = BasicExtractor.extract("c:/arquivo.txt")
data = BasicExtractor.enrich_json("c:/temp/123.json", "c:/arquivo.txt")
```

### `utils.MdManager`

Extrai e transforma DoclingDocument em Markdown, com suporte a layout multi-coluna.

```python
from utils.MdManager import MdManager

md = MdManager.export_by_columns(doc, page_no=0, manual_columns=0)
```

### `utils.Preferences`

Gerencia preferências de ferramentas em `config/<APP_SLUG>_preferences.json`
(ver `StringUtils.APP_SLUG`). O arquivo legado `config/preferences.json` é
migrado automaticamente na primeira leitura.

```python
from utils.Preferences import Preferences
from core.enum.ToolKey import ToolKey

Preferences.save_tool_prefs(ToolKey.CONSOLE, {"font_size": 12})
data = Preferences.load_tool_prefs(ToolKey.CONSOLE)
```

### `utils.ProcessStatisticsUtil`

Monitora tempo de execução, contagem de itens e estima ETA para operações longas. Os dados são persistidos via `Preferences` em `config/preferences.json` para acúmulo entre execuções.

```python
from utils.ProcessStatisticsUtil import ProcessStatisticsUtil

stats = ProcessStatisticsUtil(tool_key="LasBlackFilter")
stats.start(n=0, ntype=ProcessStatisticsUtil.POINTS, ntotal=50000)
# ... processamento ...
stats.end()

print(stats.summary)           # "ETA: 10:35:08 (restam 30.0s, media historica: 0.0s)"
print(stats.eta_str)           # "10:35:08"
print(stats.remaining_str)     # "30.0s"
print(stats.total_time_str)    # "0.0s"
print(stats.elapsed_str)       # "25.3s"
```

**Constantes de tipo (NType):**
```python
ProcessStatisticsUtil.PIXELS    # "pixels"
ProcessStatisticsUtil.FEATURES  # "features"
ProcessStatisticsUtil.MBYTES    # "mbytes"
ProcessStatisticsUtil.POINTS    # "points"
ProcessStatisticsUtil.FILES     # "files"
ProcessStatisticsUtil.LINES     # "lines"
ProcessStatisticsUtil.ITEMS     # "items"
```

**Regras:**
- A classe é instanciada automaticamente em `BasePlugin` como `self.statistics`.
- `start()` carrega o histórico do disco via `Preferences.load_tool_prefs()`.
- `end()` persiste os dados acumulados via `Preferences.save_tool_prefs()`.
- Na primeira execução (sem dados históricos), assume **30s** como ETA padrão.
- Herda de `BaseUtil`.

### `utils.LasUtil`

Utilitário estático para leitura de metadados e processamento de arquivos LAS/LAZ (nuvens de pontos).

```python
from utils.LasUtil import LasUtil

info = LasUtil.get_info("nuvem.las", tool_key=ToolKey.LAS_BLACK_FILTER.value)
print(info["point_count"])   # 1_234_567
print(info["has_rgb"])       # True

n = LasUtil.get_point_count("nuvem.las")
has = LasUtil.has_rgb("nuvem.las")
bbox = LasUtil.get_bounding_box("nuvem.las", sample_size=10000)

rgb = LasUtil.get_rgb_arrays("nuvem.las")
print(rgb["red"].shape)     # (1234567,)

# Filtrar pontos com máscara
las = laspy.read("nuvem.las")
mask = las.red > 10
n_salvos = LasUtil.create_filtered_las(las, mask, "saida_filtrada.las")

# Resolver caminho de saída com sufixo
output = LasUtil.resolve_output_path("nuvem.las", suffix="_filtrado")
# → "nuvem_filtrado.las"

# Garantir diretório de saída
LasUtil.ensure_output_dir("pasta/saida/arquivo.las")
```

**Métodos:**

| Método | Descrição | Retorno |
|--------|-----------|---------|
| `get_info(path)` | Metadados completos (point_count, has_rgb, dimension_names) | `dict` |
| `get_point_count(path)` | Total de pontos (0 se erro) | `int` |
| `has_rgb(path)` | True se possui bandas red/green/blue | `bool` |
| `get_bounding_box(path, sample_size=10000)` | Bounding box aproximada (x/y/z min/max) | `dict` |
| `get_rgb_arrays(path)` | Lê bandas RGB como arrays numpy int64 | `dict[str, np.ndarray]` |
| `create_filtered_las(las, mask, output_path)` | Cria LAS filtrado a partir de máscara booleana | `Optional[int]` |
| `ensure_output_dir(output_path)` | Garante que o diretório do output existe | `bool` |
| `resolve_output_path(input_path, suffix, output_dir)` | Resolve caminho com sufixo no nome | `str` |

**Detalhamento:**

**`get_rgb_arrays(path, tool_key)`** — Lê as bandas RGB de um LAS como arrays numpy dtype int64.
Retorna dict vazio se o LAS não tiver RGB ou em caso de erro.
Levanta `FileNotFoundError` / `ValueError` nas validações de path.

**`create_filtered_las(las, mask, output_path, tool_key)`** — Cria um novo arquivo LAS aplicando uma máscara booleana aos pontos do objeto `LasData` original.
- `las`: objeto `laspy.LasData` original (fornece header e pontos).
- `mask`: array booleano numpy (True = manter).
- `output_path`: caminho para salvar o novo LAS.
- Retorna `int` (nº de pontos salvos) ou `None` se houve erro.
- Se a máscara for vazia (0 pontos), retorna 0 sem salvar.

**`ensure_output_dir(output_path, tool_key)`** — Cria o diretório pai do caminho com `os.makedirs(exist_ok=True)`.
Retorna True se o diretório existe (ou foi criado), False em caso de erro.

**`resolve_output_path(input_path, suffix="_filtrado", output_dir=None)`** — Gera um caminho de saída combinando diretório (opcional), nome base do input e sufixo antes da extensão.
- Se `output_dir` for None, mantém o mesmo diretório do input.
- Exemplo: `"c:/dados/nuvem.las"` + `"_filtrado"` → `"c:/dados/nuvem_filtrado.las"`

**Regras:**
- Todos os métodos aceitam `tool_key: str = ToolKey.UNTRACEABLE.value`.
- Herda de `BaseUtil`.
- `get_info`, `get_rgb_arrays`: levantam `FileNotFoundError` se o arquivo não existir.
- `get_info`, `get_rgb_arrays`: levantam `ValueError` se a extensão não for `.las` ou `.laz`.
- `create_filtered_las` delega a criação de diretório para `ensure_output_dir`.

### `utils.RecentProjectsManager`

Gerencia a lista de projetos recentes em arquivo próprio.

```python
manager = RecentProjectsManager()
manager.add_recent("C:/projetos/MeuProjeto.mtl")
recents = manager.get_recents()
```

### `utils.las.LasLayerProjection`

Utilitário estático para leitura de CRS e reprojeção de arquivos LAS/LAZ. Classe irmã de `LasLayerSource` em `utils/las/LasLayerProjection.py`.

```python
from utils.las.LasLayerProjection import LasLayerProjection

# Detectar CRS automaticamente
crs = LasLayerProjection.get_crs("nuvem.las", tool_key=ToolKey.LAS_REPROJECTION.value)
print(crs)  # "EPSG:31983" ou "" se não encontrado

# Reprojetar LAS
result = LasLayerProjection.reproject_las(
    input_path="nuvem.las",
    output_path="nuvem_reprojetada.las",
    source_crs="EPSG:4326",
    target_crs="EPSG:31983",
    tool_key=ToolKey.LAS_REPROJECTION.value,
)
print(result["n_points"])   # 1_234_567
print(result["error"])      # None
```

**Métodos:**

| Método | Descrição | Retorno |
|--------|-----------|---------|
| `get_crs(path)` | Lê CRS do header do LAS via VLRs | `str` (ex: "EPSG:31983" ou "") |
| `reproject_las(input_path, output_path, target_crs, source_crs)` | Reprojeta nuvem LAS/LAZ | `dict` com n_points, output_path, error |

**Detalhamento:**

**`get_crs(path, tool_key)`** — Lê o CRS dos VLRs do LAS. Retorna string vazia se não encontrado.
- Levanta `FileNotFoundError` se o arquivo não existir.
- Levanta `ValueError` se a extensão não for `.las` ou `.laz`.

**`reproject_las(input_path, output_path, target_crs, source_crs, tool_key)`** — Transforma coordenadas X, Y, Z usando `pyproj.Transformer`.
- `source_crs` opcional: se vazio, tenta detectar automaticamente com `get_crs()`.
- Requer `pyproj` instalado (em `requirements.txt`).
- Retorna dict com `n_points`, `output_path`, `source_crs`, `target_crs`, `error`.
- Se `source_crs` não informado e não detectável, levanta `ValueError`.

**Regras:**
- Todos os métodos aceitam `tool_key: str = ToolKey.UNTRACEABLE.value`.
- Herda de `BaseUtil`.
- `get_crs` e `reproject_las` levantam `FileNotFoundError` / `ValueError` nas validações de path.

### `utils/vector/VectorLayerSource`

Leitura de dados vetoriais (.shp, .gpkg, .csv).

```python
from utils.vector.VectorLayerSource import VectorLayerSource
data = VectorLayerSource.read("dados.shp", tool_key=ToolKey.MEU_PLUGIN.value)
```

### `utils/raster/RasterLayerSource`

Leitura de metadados de rasters GeoTIFF (placeholder).

```python
from utils.raster.RasterLayerSource import RasterLayerSource
meta = RasterLayerSource.read_metadata("imagem.tif", tool_key=ToolKey.MEU_PLUGIN.value)
```

### `utils.StringUtils`

Fonte única da **identidade da aplicação**. Para renomear o software, altere
apenas estas constantes — UI, logs e arquivos derivam todas delas:

```python
from utils.StringUtils import StringUtils

StringUtils.APP_NAME   # "Aetheris ToolBox"  → nome exibido na UI
StringUtils.APP_SLUG   # "AetherisToolBox"   → nome de arquivos (log, prefs...)
StringUtils.APP_ID     # "aetheris"          → identificador interno (dirs temp)
```

Também reúne catálogos de extensões (`LAS_EXTENSIONS`, `VECTOR_EXTENSIONS`,
`RASTER_EXTENSIONS`, `DOCUMENT_EXTENSIONS`) e os helpers `get_extensions_list()`
e `get_extensions_filter()`.

### `utils.FolderStructureUtil` — engine das estruturas de pastas

**Engine reutilizável** (Contrato 7) que descreve, valida e materializa estruturas
de pastas em disco. O **mesmo sistema** serve às DUAS raízes do projeto, cada uma
com a **sua própria** estrutura declarada em uma subclasse:

| Raiz | Subclasse | Estrutura |
|---|---|---|
| `VERRA_Farmer` — informação **PÚBLICA** | `utils.ProjectStructureUtil` | `01_...`/`14_RELATORIOS` + anos |
| `VERRA_DATA` — informação **PRIVADA** | `utils.VeraDataStructureUtil` | `Consolidado/` + `<OS>/Limites` + `<OS>/ZM` + `<OS>/Areas` + `<OS>/Centroides` + `<OS>/CARs/<CAR>` |

Cada subclasse declara apenas `ROOT_NAME`, `STRUCTURE` (fonte única do conteúdo
de UMA pasta-chave), `KEY_PREFIX` (`OS_` na pública, `""` na privada),
`RESERVED_FOLDERS` (pastas da raiz que NÃO são pastas-chave) e `BASE_FILES_DIR`.
O engine deriva `FOLDER_NAMES`, `FOLDER_TEMPLATES`, `SPECIAL_FOLDER`,
`SPECIAL_ENTRIES` e `SPECIAL_TEMPLATE` (`derive()`) e oferece `discover`,
`is_reserved`, `extract_key`, `normalize_key`, `normalize_os_key`, `keys_match`, `folder`,
`to_relative_path`, `resolve_path`, `collect_created` e `ensure_folder`.

**Normalização e casamento de chaves (`normalize_os_key`/`keys_match`)** — a chave é
TEXTO e a saída de OS numérica usa no mínimo três dígitos (`39` → `039`), mas os
zeros à esquerda continuam não diferenciando duas chaves:
`"50"` ≡ `"050"` e `"169a"` ≡ `"169A"`; apenas a LETRA diferencia (`169` ≠ `169A`)
e chaves fora do padrão numérico só casam exatamente. `folder()` procura primeiro o
par EXATO e, sem ele, o tolerante — por isso `folder(root, "50")` encontra a pasta
`OS_050_...` (a pública expõe o mesmo atalho como `ProjectStructureUtil.same_os`).

### `utils.ProjectStructureUtil` — estrutura PÚBLICA (VERRA_Farmer)

**FONTE ÚNICA da estrutura dos projetos (OS)** — a pasta-mãe `VERRA_Farmer` —,
montada sobre o engine acima. Toda a estrutura é descrita por UM dicionário —
`PROJECT_STRUCTURE` — que você alimenta; os acessores
(`DEFAULT_PROJECT_FOLDERS`, `PROJECT_FOLDER_TEMPLATES`, `DOCUMENT_YEARS_FOLDER`,
`DEFAULT_YEARS`, `DOCUMENT_TEMPLATE`) são **derivados** dele e consumidos pelo
scanner, pelo plugin, pelo banco de dados e pelas cores:

```python
from utils.ProjectStructureUtil import ProjectStructureUtil

ProjectStructureUtil.PROJECT_STRUCTURE   # fonte única (edite este dicionário)
```

Tipos de nó (recursivo):

- `None` → pasta vazia (folha);
- `{ ... }` → pasta com itens filhos;
- `"arquivo.ext"` → ARQUIVO BASE copiado de `BASE_FILES_DIR`;
- `BaseFile(source=..., content=..., overwrite=...)` → arquivo base com opções;
- `Years(years=[...], template={...})` → pasta que se expande em uma subpasta por ano.

```python
"14_RELATORIOS": {
    "Laudos Analises de Solo": {"Fertilidade": {"Excel": None, "PDF": None}},
    "modelo.xlsx": BaseFile(source="relatorios/modelo.xlsx"),  # arquivo base
},
"03_ENVIO_DE_DOCUMENTOS": Years(years=range(2019, 2028), template={...}),
```

```python
projects = ProjectStructureUtil.discover_projects(mother)
data = ProjectStructureUtil.collect_created_data(project)
```

### `utils.VeraDataStructureUtil` — estrutura PRIVADA (VERRA_DATA)

**FONTE ÚNICA da estrutura PRIVADA** — a pasta de BACKUP GERAL da base
(`<BASE_DADOS>/VERRA_DATA`) —, montada sobre o MESMO engine. A raiz é resolvida
por `root()` nesta ordem: variável de ambiente `AETHERIS_VERRA_DATA` →
preferência `ProjectStructure.verra_data_folder` →
`<pai da pasta-mãe>/BASE_DADOS/VERRA_DATA` → `DEFAULT_ROOT`.

```
<BASE_DADOS>/VERRA_DATA/Consolidado/limites.shp           → completão de limites
<BASE_DADOS>/VERRA_DATA/Consolidado/zonas_manejo.shp      → completão de zonas
<BASE_DADOS>/VERRA_DATA/Consolidado/areas_controle.shp    → completão de áreas de controle
<BASE_DADOS>/VERRA_DATA/Consolidado/centroides.shp        → completão de centroides
<BASE_DADOS>/VERRA_DATA/<OS>/Limites/<OS>_limites.shp     → limites da OS
<BASE_DADOS>/VERRA_DATA/<OS>/ZM/<OS>_zonas_manejo.shp     → zonas de manejo da OS
<BASE_DADOS>/VERRA_DATA/<OS>/Areas/<OS>_areas_controle.shp → áreas de controle da OS
<BASE_DADOS>/VERRA_DATA/<OS>/Centroides/<OS>_centroides.shp → centroides da OS
<BASE_DADOS>/VERRA_DATA/<OS>/CARs/<CAR>/Shapes/... → camadas CAR
<BASE_DADOS>/VERRA_DATA/<OS>/CARs/<CAR>/PDF/... → documentos CAR
```

Nomenclatura padronizada dos CARs: cada camada usa o formato
`<CAR>_<CATEGORIA>.<extensão>` e cada documento usa
`<CAR>_<TIPO_DOCUMENTO>[_NN].pdf`. O tipo do documento é classificado pelo
nome original, com categorias como `DEMONSTRATIVO`, `RECIBO`, `SIMCAR`,
`CONSULTA_SICAR`, `MAPA`, `CANCELADO`, `DECLARACAO`, `CAR` e `OUTRO`.

As pastas de OS são nomeadas apenas pela CHAVE canônica (`220`; `39` sai como
`039`) e `Consolidado` é
**reservada** (não entra na descoberta):

```python
from utils.VeraDataStructureUtil import VeraDataStructureUtil

root = VeraDataStructureUtil.root()          # raiz resolvida
VeraDataStructureUtil.discover(root)         # pastas de OS (sem o Consolidado)
VeraDataStructureUtil.folder(root, "220")    # pasta de UMA OS
VeraDataStructureUtil.consolidated_folder(root)
VeraDataStructureUtil.mode_folder(root, "220", VeraDataStructureUtil.ZONAS_FOLDER)
VeraDataStructureUtil.ensure_mode_folder(root, "220", VeraDataStructureUtil.LIMITES_FOLDER)
VeraDataStructureUtil.cars_folder(root, "220")
VeraDataStructureUtil.ensure_cars_folder(root, "220")
```

O modo de zonas refinadas reutiliza a pasta privada `ZM`, mantendo arquivos
independentes: `Consolidado/zonas_manejo_refinadas.shp` e
`<OS>/ZM/<OS>_zonas_manejo_refinadas.shp`.

Constantes: `LIMITES_FOLDER` (`Limites`), `ZONAS_FOLDER` (`ZM`),
`AREAS_FOLDER` (`Areas`), `CENTROIDES_FOLDER` (`Centroides`),
`CARS_FOLDER` (`CARs`),
`CONSOLIDATED_FOLDER` (`Consolidado`).

### `utils.MalhaLookup` — ponto → polígono em MALHAS públicas (OFFLINE)

Motor COMPARTILHADO do enriquecimento: dado o shape de uma malha oficial e uma
lista de pontos `(latitude, longitude)`, devolve os ATRIBUTOS do polígono que
contém cada ponto — sem rede. Agrupa os pontos em células de 0,5°
(`CELL_DEGREES`), faz UMA leitura ESPACIAL por célula
(`VectorLayerSource.read_geodataframe(..., bbox=...)`) e resolve o
point-in-polygon LOCALMENTE (`shapely.covers`), com cache de sessão por
`caminho + campos`. O CRS vem do `.prj` (malha projetada tem bbox e pontos
transformados por `pyproj`).

```python
from utils.MalhaLookup import MalhaLookup

MalhaLookup.lookup(shape, -48.3336, -10.1840, ("NM_BIOMA",))   # {"NM_BIOMA": "CERRADO"}
MalhaLookup.lookups(shape, points, ("NM_MUN", "SIGLA_UF"), tool_key, progress_cb)
MalhaLookup.plan_seconds(shape, points)                        # ETA da fase
MalhaLookup.clean_text("Mata Atlântica")                       # "MATA_ATLANTICA"
```

Best-effort: malha ausente/ilegível (ou sem os campos pedidos) não interrompe o
fluxo — os campos saem vazios e o erro vai para o log (`MALHA_*`).

### `utils.PublicDataStructureUtil` — base PÚBLICA (malhas oficiais)

**FONTE ÚNICA da pasta das BASES PÚBLICAS** (`<BASE_DADOS>/PUBLICOS`) — as
malhas OFICIAIS de referência (shapefiles de domínio público) lidas OFFLINE
pelas ferramentas. Hoje hospeda as malhas do IBGE: a MALHA MUNICIPAL e a MALHA
DE BIOMAS. A raiz é resolvida por `root()` nesta ordem: variável de ambiente
`AETHERIS_PUBLIC_DATA` → preferência `ProjectStructure.public_data_folder` →
`<pai da pasta-mãe>/BASE_DADOS/PUBLICOS` → `DEFAULT_ROOT`.

```
<BASE_DADOS>/PUBLICOS/IBGE_BR_Municipios_2025/BR_Municipios_2025.shp
<BASE_DADOS>/PUBLICOS/IBGE_BIOMAS/lml_bioma_e250k_v20250911_A.shp
```

```python
from utils.PublicDataStructureUtil import PublicDataStructureUtil

root = PublicDataStructureUtil.root()          # raiz resolvida
PublicDataStructureUtil.municipios_folders()   # pastas IBGE_BR_Municipios_* (mais nova primeiro)
PublicDataStructureUtil.municipios_shape()     # .../BR_Municipios_2025.shp (None se ausente)
PublicDataStructureUtil.biomas_shape()         # .../lml_bioma_e250k_v20250911_A.shp
```

Atualizar a base pública é só trocar os arquivos em disco: a versão **mais
nova** é descoberta automaticamente — pasta do ANO mais recente
(`IBGE_BR_Municipios_2026` > `..._2025`) e shape mais novo da pasta
(`lml_bioma_e250k_v<AAAAMMDD>_A.shp`) — sem reconfigurar nada.
`AETHERIS_IBGE_MUNICIPIOS` / `AETHERIS_IBGE_BIOMAS` (arquivo) forçam um shape.

### `utils.AltimetriaApi`, `utils.LocalidadeApi` e `utils.BiomaApi` — enriquecimento

Clientes do enriquecimento dos centroides das feições da Base de Limites. Todos
são **best-effort**: falha de rede/malha NÃO interrompe o fluxo do chamador — o
valor sai vazio (`None`/`""`) e o erro vai para o log.

| Classe | Fonte | Métodos |
|---|---|---|
| `utils.AltimetriaApi` | Open Topo Data (REDE) — `api.opentopodata.org/v1/srtm90m` | `elevations(points, tool_key, progress_cb)` → elevações em metros (`None` quando a API não cobre o ponto); lotes de 100 |
| `utils.LocalidadeApi` | MALHA MUNICIPAL do IBGE (OFFLINE) — `PublicDataStructureUtil.municipios_shape()` | `lookup(longitude, latitude, tool_key)` → `{"municipio", "estado", "regiao", "pais"}`; `lookups(points, tool_key, progress_cb)`; `plan_seconds(points)`; `shape_path(tool_key)` |
| `utils.BiomaApi` | MALHA DE BIOMAS do IBGE (OFFLINE) — `PublicDataStructureUtil.biomas_shape()` | `lookup(longitude, latitude, tool_key)` → `{"bioma"}`; `lookups(points, tool_key, progress_cb)`; `plan_seconds(points)`; `shape_path(tool_key)` |

As duas de malha são wrappers finos do `utils.MalhaLookup`. O `progress_cb` das
três é `(processados, total, eta_segundos)`, com o `eta` RESTANTE projetado pela
taxa medida — ou seja, o ETA se auto-corrige a cada lote/célula
(`elapsed / done × (total - done)`).

A `LocalidadeApi` sai do shape municipal: `NM_MUN` → `MUNICIPIO`, `SIGLA_UF` →
`ESTADO`, `NM_REGIAO` → `REGIAO` (`NORTE`/`NORDESTE`/`CENTRO-OESTE`/`SUDESTE`/
`SUL`) e o país é sempre `BRASIL` dentro do território. A `BiomaApi` sai do
shape de biomas: `NM_BIOMA` → `BIOMA` (`AMAZONIA`, `CAATINGA`, `CERRADO`,
`MATA_ATLANTICA`, `PAMPA`, `PANTANAL`). Medido na base real: **1277 talhões →
~8 s nas duas malhas juntas**, **1277/1277 resolvidos**, sem NENHUMA requisição
de rede.

```python
from utils.AltimetriaApi import AltimetriaApi
from utils.BiomaApi import BiomaApi
from utils.LocalidadeApi import LocalidadeApi

AltimetriaApi.elevations([(-10.184, -48.3336)])          # [259.0]
LocalidadeApi.lookup(-48.3336, -10.1840)
# {"municipio": "PALMAS", "estado": "TO", "regiao": "NORTE", "pais": "BRASIL"}
BiomaApi.lookup(-48.3336, -10.1840)
# {"bioma": "CERRADO"}
```

Limites respeitados: a altimetria usa **100 pontos por requisição** e **1 chamada
por segundo** (`MIN_INTERVAL_S`), com 2 retentativas por lote; as malhas cobrem
apenas o Brasil — fora do território os campos saem vazios. O texto é
normalizado como sempre foi (MAIÚSCULAS, sem acento, espaços → `_`:
`São Paulo` → `SAO_PAULO`, `Mata Atlântica` → `MATA_ATLANTICA`), então o que já
está gravado nos shapes continua batendo.

### `utils.ProjectStructureSnapshot`

Scanner ISOLADO da estrutura das OS (puro — sem banco e sem UI). O scan lista
**todas** as pastas e arquivos de cada pasta `OS_*` (recursivo, caminhos
relativos) e guarda, por arquivo, o **tamanho** (`sizes`) e a **data da última
modificação** (`modified`):

```python
from utils.ProjectStructureSnapshot import ProjectStructureSnapshot

snapshot = ProjectStructureSnapshot.scan(mother)
# {scope: {"folders": [...], "files": [...], "sizes": {...}, "modified": {...}}}
```

Ignora os temporários do Office (`~$*`), **qualquer** changelog em
`11_AGROROBOTICA/*_CHANGELOG.DOCX` (case-insensitive), pastas internas (`.git`,
`.svn`, `.hg`, `__pycache__`, `.venv`, `venv`, `node_modules`) e arquivos de
sistema (`desktop.ini`, `Thumbs.db`) — o documento não entra como criado,
removido nem modificado.

`encode(entry)`/`decode(payload)` compactam o snapshot em **um** documento do
Firestore (`blob` gzip+base64): sem isso, OS grandes passavam do limite de
1 MiB e o snapshot nunca era gravado.

### `utils.ProjectStructureChangeDetector`

Componente ISOLADO de detecção/classificação (sem Qt, sem banco e sem UI).
Compara o snapshot anterior com o atual e classifica as mudanças:

```python
from utils.ProjectStructureChangeDetector import ProjectStructureChangeDetector

changes = ProjectStructureChangeDetector.detect(previous, snapshot)
```

- `added_folders` / `removed_folders`;
- `folder_renames` / `folder_moves` — validação por árvore (subpastas +
  arquivos + tamanhos); só declara quando o par é único;
- `added_files` / `removed_files` / `modified_files`;
- `renamed_files` (mesma pasta + mesmo tamanho) e `moved_files` (mesmo nome +
  mesmo tamanho, pasta diferente).

Só classifica pares não ambíguos (1 antigo × 1 novo no mesmo grupo).

### `utils.ProjectStructureChangelog`

Grava o changelog da estrutura em Word, por OS, criando o documento sob
demanda e inserindo cada novo bloco no topo (o mais recente primeiro):

```python
from utils.ProjectStructureChangelog import ProjectStructureChangelog

operator = {"name": "Fulano", "email": "fulano@x.com", "machine": "PC-01"}
result = ProjectStructureChangelog.append_changes(
    os_folder, change, operator=operator
)
# result -> {"written": bool, "created_folder": bool, "path": str}
```

Caminho: `<pasta da OS>/11_AGROROBOTICA/OS_<numero>_CHANGELOG.DOCX`.

`operator` é opcional: quando informado, cada bloco recebe a linha
`Conferido por: Nome (email) — MAQUINA` logo abaixo da data/hora. O utilitário
**não** resolve a identidade sozinho (não importa Firebase) — quem chama passa
o operador. Autoria é de **quem executou a conferência**; o filesystem não
guarda quem alterou cada arquivo.

Quando o dicionário da alteração traz `first_run: True` (primeira detecção da
OS — ver `StructureSyncService._compact_first_runs`), o bloco recebe apenas
`Primeira inicialização: estrutura completa registrada como linha de base.` em
vez dos bullets de pastas/arquivos.

### `utils.OsReportGenerator`

Gera o **relatório da OS** a partir de um TEMPLATE Word: o template é a fonte do
layout e fica pré-preenchido com os campos no formato `{{chave}}`; o gerador
apenas troca cada campo pelo valor recebido e salva o `.DOCX` pronto.

```python
from utils.OsReportGenerator import OsReportGenerator

path = OsReportGenerator.generate(
    {"os": "169A", "cliente": "Fulano"},   # chave do template -> valor
    os_folder="C:/.../OS_169A_AGUA_VIVA",  # pasta da OS (destino)
    os_key="169A",
    tool_key=ToolKey.OS_TRACKER.value,
)
# path -> ".../OS_169A_AGUA_VIVA/14_RELATORIOS/Relatorio Geral Projeto/
#          OS_169A_Relatorio Geral Projeto_20261023134420.DOCX"
```

- **Destino**: `<pasta da OS>/14_RELATORIOS/<TIPO>/` — `14_RELATORIOS` e a pasta
  do tipo são criadas se não existirem. Sem pasta de OS (registro sem pasta em
  disco), cai no temp do sistema.
- **Nome do arquivo**: `OS_<chave>_<TIPO>_<AAAAMMDDHHMMSS>.DOCX`
  (`report_path`); o TIPO vem de `REPORT_TYPE` (`"Relatorio Geral Projeto"`) e a
  pasta de `REPORTS_FOLDER` (`"14_RELATORIOS"`). `report_folder` devolve a pasta
  garantida.
- Template: `core/template/MODELO_RELATORIO_OS.docx` (o cabeçalho/rodapé da
  Agrorobótica é preservado). **Editar o template é a forma de mudar o
  relatório** — nenhuma alteração de código é necessária.
- Cobre o corpo, as **tabelas** (recursivamente, inclusive aninhadas) e o
  cabeçalho/rodapé; quando o Word divide um campo entre vários `runs` do mesmo
  parágrafo, o texto é remontado antes da troca.
- Campos sem valor no mapa são deixados como estão (útil para detectar erro de
  digitação no template); `None` vira string vazia.
- Quem monta os valores é o domínio (`OsTrackerService.report_data`), não o
  gerador — o gerador não conhece as chaves da OS.



## ✅ Regras de uso

- **Nunca** duplique lógica de utilitário em plugins se já houver implementação em `utils/`.
- **Nunca** use `QFileDialog` diretamente fora de `utils.ExplorerUtils`.
- **Nunca** use `QMessageBox` diretamente fora de `utils.MessageBox`.
- **Sempre** use `JsonUtil` para JSON temporários em vez de manipulação manual de arquivos.
- **Use `FormatUtils`** para datas e tamanhos, não adicione formatação personalizada em cada lugar.
- **Use `ProjectUtil`** para `.mtl`; não manipule manualmente o formato JSON do projeto.
- **Se um utilitário não existe, crie-o em `utils/`** e documente a nova função nesta skill.
- **Toda classe util DEVE herdar de `BaseUtil`.**

## 🚫 Proibido: Import de PySide6/Qt no terminal

**Nunca** execute comandos como `python -c "from PySide6.QtWidgets import ..."` ou `python -c "from resources.widgets.X import Y"` no terminal para verificar código. O PySide6/Qt **trava** ao importar widgets fora de um `QApplication` — não há contexto gráfico, e o terminal congela sem resposta.

**Sempre use `ast.parse` para verificação sintática:**
```powershell
python -c "import ast; ast.parse(open('arquivo.py', encoding='utf-8').read()); print('✓ OK')"
```

Para testes completos, execute o aplicativo real (`main.py`).

## 🔧 Boas práticas

- Prefira interfaces estáticas simples e fáceis de chamar em plugins.
- Ao criar um novo utilitário, mantenha-o genérico e sem dependências de UI sempre que possível.
- Registre a nova dependência em `requirements.txt` se o utilitário precisar de uma biblioteca externa.
- Se o utilitário exige UI, a implementação deve ficar em `utils/` e expor API limpa para plugins.
- Todo método público DEVE aceitar `tool_key: str = ToolKey.UNTRACEABLE.value` como parâmetro nomeado.
- Use `BaseUtil._get_logger(tool_key, "ClassName")` para logging, nunca `LogUtils` diretamente.

## 📌 Exemplo de uso correto

```python
from utils.ExplorerUtils import ExplorerUtils
from utils.MessageBox import MessageBox
from utils.FormatUtils import FormatUtils
from utils.JsonUtil import JsonUtil

path = ExplorerUtils.open_file("Abrir arquivo", file_filter="JSON (*.json)")
if not path:
    MessageBox.show_warning("Arquivo não selecionado")
    return

content = JsonUtil.read_json(path)
MessageBox.show_info("Arquivo carregado com sucesso")
print(FormatUtils.format_size(len(str(content))))

```

### Convenção de chaves de OS

`normalize_os_key` é a fonte compartilhada para nomes de OS. Chaves numéricas
usam no mínimo três dígitos (`39` → `039`, `50` → `050`, `60` → `060`), letras
continuam parte da chave (`169A`) e valores acima de 999 não são truncados.
`keys_match` permanece tolerante aos zeros para localizar dados legados.
