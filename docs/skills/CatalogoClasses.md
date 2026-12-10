# Catálogo de Classes — Aetheris ToolBox

## core/ — Núcleo do Sistema

### core/config/
| Classe | Descrição |
|---|---|
| `BootStrap` | Singleton que orquestra toda a inicialização da aplicação (ambiente, logging, QApplication, registro de ferramentas, MainWindow) |
| `LogUtils` | Logger que escreve eventos JSON por **canal**: o canal padrão (`main`) vai para `log/` e canais nomeados (ex: `database`) vão para subpastas próprias — ver SKILL_DATABASE.md |
| `LogCleanup` | Limpeza de logs antigos por canal, mantendo os N arquivos mais recentes (`run(max_files, channel)`) |
| `LogFilter` | Filtro customizado para o sistema de logging (formatação, nível, etc.) |
| `MenuManager` | Gerencia a construção da toolbar com grupos de ferramentas (ToolGroup) e emite sinais ao clicar em um botão |
| `ToolRegistry` | Registry singleton que armazena e gerencia todas as definições de ferramentas (Tool) do sistema |

### core/enum/
| Classe | Descrição |
|---|---|
| `ToolKey` | Enum com chaves padronizadas das ferramentas (HOME, CONSOLE, LOGVIEWER, FILE_MANAGER, ...) |
| `ToolType` | Enum com categorias visuais das ferramentas (SYSTEM, LAYOUTS, FOLDER, VECTOR, AGRICULTURE, RASTER, IMAGE, POINTS) |

### core/manager/
| Classe | Descrição |
|---|---|
| `SignalCatalog` | Catálogo que define todos os sinais do sistema como atributos de uma classe QObject |
| `SignalManager` | Singleton orquestrador de sinais, gerencia emissão e conexão de eventos globais entre componentes |

### core/model/
| Classe | Descrição |
|---|---|
| `BasePlugin` | Classe base para todos os plugins/ferramentas. Fornece logger automático, métodos load/save de preferências e emite sinais de tool_opened/tool_closed |
| `Tool` | Modelo de ferramenta com lazy loading: só instancia o widget QWidget sob demanda via factory |
| `BaseModel` | Modelo base do sistema, pai de todos os models (id, nome, descrição e auditoria de criação/modificação) |
| `Culture` | Modelo de cultura plantada em um talhão (ciclo, safra, área plantada e colheita) |
| `Field` | Modelo de talhão de uma fazenda, que possui várias culturas (Culture); a área do talhão permanece definida nele |
| `Farm` | Modelo de fazenda, que possui vários talhões (Field) |
| `SubOS` (REMOVIDO) | O sistema de SubOS foi eliminado: a OS é TEXTO e pode conter LETRA (ex.: `169A`), que é o que diferencia as OS de um mesmo projeto |
| `WorkOrder` | Modelo de ordem de serviço (OS): a OS é texto e pode conter letra; cliente/nome comercial/CNPJ ficam na própria OS |

### core/ui/
| Classe | Descrição |
|---|---|
| `MainWindow` | Janela principal do sistema (QMainWindow frameless). Contém AppBar, toolbar com ToolGroups, Workspace e ProgressBar global. O resize frameless é feito via `WM_NCHITTEST` no `nativeEvent`, sempre em pixels FÍSICOS (`GetWindowRect` + margem escalada pelo `devicePixelRatioF()`) para funcionar em telas com escala |
| `Workspace` | Área de trabalho com QTabBar + QStackedWidget. Gerencia abas (abrir, fechar, arrastar) com lazy loading por ferramenta |
| `hud_loader` | Utilitário para exibir HUD loading overlay durante operações longas |
| `HudCircularRingsLoader` | Widget de loading visual com anéis circulares animados |

### core/dialogs/
| Classe | Descrição |
|---|---|
| `LogDetailDialog` | Diálogo de detalhes de log, exibe informações completas de uma entrada de log |

### core/firebase/
| Classe | Descrição |
|---|---|
| `FirebaseConfig` | Leitura de credenciais/parâmetros do Firebase via Preferences ou variáveis de ambiente |
| `FirebaseAuthService` | Autenticação (login/logout/refresh de token) via REST do Firebase Auth |
| `FirebaseServiceAccountAuth` | Token OAuth2 via conta de serviço (Admin SDK) — dispensa Web API Key e login de usuário; cache + renovação automática |
| `FirebaseTokenProvider` | Resolve o token Bearer (conta de serviço primeiro; senão sessão de usuário) |
| `FirestoreService` | Operações REST no Cloud Firestore (`get_document`, `save_document`, `save_documents`, `list_documents`, `delete_document`) com conversão automática de tipos |
| `CloudDatabaseSync` | Espelha um diretório de JSONs (`.BancoDados`) ↔ coleção Firestore (`push`/`pull`) com metadados em `.cloud/meta.json` |
| `FirebaseStorageService` | Upload/download de arquivos no Firebase Storage |
| `FirebaseWorker` | Executor assíncrono (QThread) de operações Firebase |
| `FirebaseCredentialManager` | Persistência criptografada de credenciais (`config/.firebase_auth.enc`) |

---

## plugins/ — Ferramentas (Plugins)

### plugins/home/
| Classe | Descrição |
|---|---|
| `HomeTool` | Página inicial exibida ao abrir o software. Herda de BasePlugin, exibe boas-vindas e resumo das ferramentas |

### plugins/console/
| Classe | Descrição |
|---|---|
| `ConsoleTool` | Console interativo para execução de comandos e scripts |

### plugins/log_viewer/
| Classe | Descrição |
|---|---|
| `LogViewerTool` | Visualizador de logs do sistema com filtros e busca |

### plugins/project_structure_manager/
| Classe | Descrição |
|---|---|
| `ProjectStructurePlugin` | Gerenciador de Estrutura de Projetos (herda de BasePlugin). Árvore de projetos/pastas, cards de resumo, filtro, atualização automática via QFileSystemWatcher e ações de pasta; as pastas de ano do `03_ENVIO_DE_DOCUMENTOS` são criadas por diálogo de checkboxes e as subpastas de template de uma pasta de topo (ex: `14_RELATORIOS`) são validadas na árvore e criadas junto com a pasta; toda pasta com conteúdo em disco aparece expansível (subpastas/arquivos carregados sob demanda via `set_node_expandable`) |
| `ProjectStructureScanner` (módulo) | Descoberta de projetos, validação (recursiva, incluindo as pastas de ano, o template completo de documentos e o template de subpastas das pastas de topo via `scan_project_trees`) e estatísticas; `folder_has_items(path)` indica se uma pasta tem conteúdo (indicador de expansão); `StatisticsWorker` calcula em background |
| `FolderOperations` (módulo) | Renomeação e mesclagem de pastas + abertura no explorer; re-exporta a criação (delegada a `utils/ProjectStructureCreator`); `RenameFolderWorker` |
| `StructureSyncService` (módulo) | Conferência da estrutura ao abrir a ferramenta: scan + diff + changelog Word + gravação no banco; `StructureSyncWorker` executa em background |

### plugins/project_database_manager/
| Classe | Descrição |
|---|---|
| `ProjectDatabasePlugin` | Ferramenta CENTRAL do banco de dados: cards, árvore OS/Cliente/Pastas/Anos; ATUALIZAR DADOS (consulta Firebase + re-escaneia as OS existentes) e SINCRONIZAR NUVEM (pull) |
| `ProjectDatabaseService` (módulo) | **NÃO cria OS**: re-escaneia as pastas das OS existentes e atualiza `folders`/`years`; + `ProjectDatabaseWorker` |
| `CloudProjectDatabase` (core/firebase) | **CLASSE DE BANCO (Contrato 28)**: única porta de entrada dos registros de OS (Firestore: `load_orders`/`get_order`/`save_order`/`rebuild_consolidated`) + geração dos backups JSON |
| `ProjectDatabaseStore` (core/database) | Leitura/escrita atômica dos backups JSON em `<pasta-mãe>/.BancoDados` (`load_consolidated`, `load_project`) — usada só pela `CloudProjectDatabase` |
| `CloudStructureDatabase` (core/firebase) | Classe de banco dos snapshots da estrutura (`estrutura_projetos`, com `blob` gzip+base64) e do histórico de alterações (`estrutura_changelog`) no Firestore; `load_snapshots`, `save_snapshots`, `save_changes(changes, operator=...)` — grava também `detected_by`/`detected_by_email`/`machine`; `load_changes(limit, os_number="")` — últimas alterações (filtradas por OS quando informado) |

### plugins/os_tracker/
| Classe | Descrição |
|---|---|
| `OsTrackerPlugin` | Ferramenta CENTRAL de Acompanhamento de OS: seleciona a OS; os painéis são **Origem**, **Seleção**, **Dados Gerais**, **Atalhos** e **Últimas alterações da OS**; o painel **Dados Gerais** exibe TODOS os dados em um único `GridLabel` de **2 colunas**, na mesma formatação — OS, cliente, pastas criadas, anos criados e as infos de cada base do banco (**Feições/Área — Limites** e **Feições/Área — Zonas de manejo**); o painel **Atalhos** (`GridButtonPanel`) abre a **pasta da OS**, **um botão por link registrado** (`LIMITES`/`ZONAS DE MANEJO` — escondido quando a OS não tem o registro, abrindo a PASTA do arquivo), o **changelog Word** da OS (`11_AGROROBOTICA/OS_<chave>_CHANGELOG.DOCX`) e **BAIXAR RELATÓRIO** (gera o relatório da OS em `14_RELATORIOS/<TIPO>/OS_<chave>_<TIPO>_<AAAAMMDDHHMMSS>.DOCX` e abre a pasta do relatório) e **RELATÓRIO HTML** (gera o relatório geral do projeto em HTML — com os shapes de limites/zonas nos mapas — e abre a pasta do relatório, via o submódulo `plugins/os_tracker/report/`); o painel **Últimas alterações da OS** traz o changelog da estrutura filtrado pela chave da OS, vindo do BANCO — não do Word; cria OS (chave obrigatória — TEXTO, pode conter letra), edita OS (**EDITAR OS** — formulário `FormLineEditDialog` pré-preenchido com os campos editáveis do registro) e adiciona pastas (checklist) — tudo via `CloudProjectDatabase`/`CloudStructureDatabase` |
| `OsTrackerService` (módulo) | Lê a base (Firebase) e as alterações de UMA OS (`load_changes(os_number)`, com `change_summary`/`change_when`); lê os dados de **`limites`/`zonas_manejo`** do registro da OS (`asset_info` — `has`, `features`, `area_ha`, `file`, `source`, `source_path` e `inserted_at` — e `asset_file_path` — caminho absoluto resolvido em cascata: **absoluto → relativo à pasta-mãe → relativo à pasta da OS**, cobrindo registros antigos/fora da pasta-mãe) e formata timestamps ISO (`format_when`, reusado por `change_when`); resolve os atalhos da OS (`project_folder` e `changelog_path` — `.DOCX` via `ProjectStructureChangelog.document_path`); monta os dados do **relatório** pelo template (`report_data` — chaves `{{...}}` do `MODELO_RELATORIO_OS.docx`, SEM as últimas alterações; `EDITABLE_FIELDS`/`REPORT_ASSETS`); cria OS (`create_order`), **edita** os campos editáveis (`update_order` — nome/cliente/nome comercial/CNPJ) e adiciona pastas (`add_folders`, `ensure_project_folder`) |

### plugins/os_tracker/report/ — Relatório Geral do Projeto (HTML)
Submódulo do Acompanhamento de OS, com classes **desacopladas** (o plugin conhece apenas a fachada).

| Classe | Descrição |
|---|---|
| `OsReportHtmlService` | **Fachada** do submódulo: `generate(mother, record, tool_key)` resolve a fonte, monta os dados do template e gera o `.HTML`, devolvendo o caminho |
| `ReportSource` | **ÚNICA** classe que fala com `OsTrackerService`: resolve a pasta da OS, o arquivo de cada base (`limites`/`zonas_manejo`), a data da versão dos dados e monta o `ReportContext` com as shapes já em GeoJSON |
| `ReportDataBuilder` | Monta o objeto `window.DADOS_PROJETO`: parte do `SCHEMA` (todas as chaves com valor neutro) e aplica, na ORDEM do template, cada builder de `PANELS`; guarda a **versão do relatório** (`REPORT_VERSION`/`REPORT_VERSION_DATE` + `version_label()`, exibida SÓ no rodapé — regra de numeração em `docs/skills/SKILL_OS_REPORT.md` §11) |
| `ReportContext` | Contexto IMUTÁVEL entregue aos builders (`record`, `mother`, `tool_key`, `generated_at`, `data_version`, `asset_paths`, `shapes`) — com `value(campo)` e `shape(base)` |
| `ShapeGeoJsonReader` | Lê o vetor da base (`.shp`/`.gpkg`/`.kml`/`.kmz`/`.geojson`) via `VectorLayerSource.read_geodataframe`, reprojeta para **EPSG:4326** e devolve `FeatureCollection` só com as propriedades do template (`SHAPE_FIELDS`: `FAZENDA`/`TALHAO`/`AREA_HA` → `fazenda`/`talhao`/`area_ha`; `ZONA` → `zona`) |
| `OsReportAssets` | **Une HTML + CSS + JS** num só documento: lê o template `core/template/relatorio_geral_projeto.html` e os seus assets separados (`relatorio_geral_projeto.css` e `relatorio_geral_projeto.js`, mesma pasta) e EMBUTE o CSS e o JS no HTML (troca o `<link>`/`<script src>` pelo conteúdo) — o `.HTML` gerado sai autossuficiente, sem arquivos ao lado |
| `OsReportHtmlGenerator` | Documento + dados → `.HTML`: recebe o HTML já unido pelo `OsReportAssets` e troca o token `<!--{{DADOS_PROJETO}}-->` por `<script>window.DADOS_PROJETO = {…};</script>`; herda o DESTINO do `OsReportGenerator` (mesma pasta por TIPO) e muda só a extensão (`.HTML`) |
| `panels/PanelBuilder` | Contrato dos builders de painel (`PANEL_ID` + `PANEL_TITLE` + `build(context)`) e helper `base_info(context, key)` — resumo de uma base gravada na OS (`tem`, `contagem`, `area_ha`, `arquivo`, `origem`, `registrado`), usado pelos subpainéis 2.2/2.3; um painel pode ter **vários** builders com subnúmero (`2.1`, `2.2` …) |
| `panels/PanelVisaoGeral` | **Painel 1** — visão geral: projeto + dados contratuais **+ dados da OS** (nome, cliente, nome comercial, CNPJ e última atualização — o antigo painel "Dados da OS" foi somado aqui; a **pasta** e os **tipos de manejo** saíram para os painéis 4.1 e 3.1) |
| `panels/PanelFazendas` | **Painel 2.1** — fazendas e talhões, derivados do shape de `limites` |
| `panels/PanelLimites` | **Painel 2.2** — GeoJSON dos limites (mapa com a **legenda sobre o mapa**) + resumo da base (`base_limites`: **Talhões**, Área (ha), Arquivo, Origem e Registrado em) |
| `panels/PanelZonas` | **Painel 2.3** — GeoJSON das zonas de manejo (mapa com a **legenda sobre o mapa**) + resumo da base (`base_zonas`: **Zonas**, Área (ha), Arquivo, Origem e Registrado em) |
| `panels/PanelAtividades` | **Painel 3** — atividades: **3.1** tipos de manejo e **3.2** culturas (ainda sem fonte no banco) |
| `panels/PanelBaseDados` | **Painel 4** — base de dados: **4.1** pasta, **4.2** pastas criadas e **4.3** anos com dados |


### plugins/limites_db/

O `LimitesPlugin` tambem possui o modo **Zonas de Manejo Refinadas**. Ele usa as
mesmas regras e campos das zonas de manejo, mas grava arquivos independentes
(`zonas_manejo_refinadas.shp`, sufixo por OS `_zonas_manejo_refinadas`) e a chave
`zonas_manejo_refinadas` no registro da OS.

| Classe | Descrição |
|---|---|
| `LimitesPlugin` | Ferramenta CENTRAL com **três modos**: **Limites**, **Zonas de Manejo** e **Áreas de Controle** (GridRadio). Seleciona um vetor (SHP/GPKG/KML/KMZ/GeoJSON), mapeia os campos do modo ativo (talhão *no modo limites* / **zona** e **campo de manejo** *no modo zonas*, fazenda, OS, cliente, área informada; talhão e campo são opcionais nas zonas; nas **áreas de controle** só os campos de IDENTIFICAÇÃO (OS e fazenda) são obrigatórios, com talhão opcional); preenche a **OS manual** pelo padrão do caminho de origem (`OS_<chave>` na pasta ou `P<chave>` no arquivo) quando identificado — valor digitado pelo usuário é preservado; VALIDAR (não grava), IMPORTAR (calcula a área, grava e enriquece) e **ATUALIZAR** (procura os shapes que já existem nas pastas, pergunta se devem ser substituídos e troca as feições das OS do vetor) e **ATUALIZAR BASE** (relê os completões de LIMITES, ZONAS e ÁREAS e recarrega TODOS os shapes de TODAS as OS em todas as pastas — base + projetos — e os centroides, refazendo o enriquecimento público sem reimportar o vetor de origem); preferências são carregadas ao INICIAR (modo, vetor e valores manuais) — ao TROCAR o vetor o auto-preenchimento da OS pelo caminho manda sobre o valor das prefs (só o valor digitado é preservado) e o **mapeamento de campos nunca é persistido** (é recalculado a partir do vetor); o HUD recebe o **ETA** em todo `hud_update` ("Decorrido | ETA (horário) | Restante") e as estatísticas de execução passam pelo `self.statistics` (`ProcessStatisticsUtil`: `start(0, FEATURES, total)` no primeiro progresso, `end()` no fim e `stats_message` no console) |
| `LimitesService` (módulo) | Regras de negócio por modo (`MODE_SETTINGS`): normalização (`TALHÃO`/`ZONA`/`CAMPO`/`FAZENDA` em maiúsculas) e da **OS em TEXTO** (zeros e letra preservados — `039`, `169A`), com a **resolução da chave OFICIAL da OS** antes de gravar (`_os_key_resolver`/`_official_os_keys`/`_key_resolver`/`_official_key` — chaves do banco + das pastas `OS_*` da pasta-mãe, casando EXATO primeiro e, sem par exato, tolerante aos zeros à esquerda (`50` → `050`), com a LETRA sempre diferenciando; aplicada no `_prepare`, de modo que o campo `OS` e a `KEY` do lote já saem com a chave oficial e a cópia cai em `OS_050_...`); área calculada em hectares (`AREA_HA`) + área informada (`AREA_INF`), divergência por tolerância (%), bloqueio de duplicidade pela `KEY` apenas no modo limites (`OS-FAZENDA-TALHÃO`, ex.: `169A-FAZ_X-P3`; no modo **áreas de controle** não há `KEY` nem regra de duplicidade); no modo zonas o **CAMPO de manejo** é OPCIONAL (`FIELD_CAMPO`, campo mapeado ou valor manual) e, quando indicado, consta em todos os shapes gerados; **validação do vetor** (`validate_vector`/`vector_problems`) antes de qualquer gravação — shapefile completo (`.shp`/`.shx`/`.dbf`), CRS DEFINIDO (qualquer CRS é aceito e **reprojetado** para `EPSG:4326` por `_ensure_epsg` → `VectorLayerProjection.reproject_gdf`; sem `.prj` bloqueia), somente polígonos (`POLYGON_TYPES`), sem geometrias nulas/vazias e com `is_valid`, e vetor com pelo menos 1 feição; grava `VERRA_DATA/Consolidado/limites.shp` (completão) e o arquivo da OS em `VERRA_DATA/<OS>/Limites/<OS>_limites.shp` — no modo zonas, `VERRA_DATA/Consolidado/zonas_manejo.shp` e `VERRA_DATA/<OS>/ZM/<OS>_zonas_manejo.shp`; no modo áreas de controle, `VERRA_DATA/Consolidado/areas_controle.shp` e `VERRA_DATA/<OS>/Areas/<OS>_areas_controle.shp` (subpasta da base por modo — `MODE_SETTINGS[mode]["base_folder"]`), copia para `<pasta da OS>/08_LIMITES/TALHOES`, `<pasta da OS>/13_ZONAS_DE_MANEJO` ou `<pasta da OS>/08_LIMITES/AREAS_DE_CONTROLE` e registra `limites`/`zonas_manejo`/`areas_controle` no **registro da OS** via `CloudProjectDatabase` (o `file` gravado é **relativo à pasta-mãe** e vira **absoluto** quando o arquivo está fora dela — `_stored_file_path` — e o vetor de origem é guardado em `source` (nome do arquivo) + `source_path` (caminho completo)); **`find_existing`** lista os shapes já existentes (completão, arquivo da OS na base e cópia no projeto) e, com `LimitesImportConfig.update=True`, a gravação **substitui** as feições das OS do lote (`_replace_and_write`, sem checagem de duplicidade) preservando as demais OS; **enriquecimento público automático** — cada feição ganha um centroide (via `CentroideService` + `utils.AltimetriaApi`/`utils.LocalidadeApi`) e os campos `MUNICIPIO`/`ESTADO`/`PAIS`/`ALTITUDE` entram em `LIMITES_FIELDS`/`ZONAS_FIELDS`/`AREAS_FIELDS` (presentes em TODOS os shapes, vazios quando a consulta falha — best-effort); `_centroides_consolidated_path`/`_centroides_os_path` gravam os centroides SÓ na base privada (`Consolidado/centroides.shp` + `<OS>/Centroides/<OS>_centroides.shp`, e `centroides_zonas.shp`/`<OS>_centroides_zonas.shp` no modo zonas, `centroides_areas.shp`/`<OS>_centroides_areas.shp` no modo áreas de controle); **`reload_all`/`reload_base`** releem os completões dos TRÊS modos (o modo sem completão é ignorado e reportado em `skipped`), reescrevem completão + arquivo de cada OS na base + cópias nos projetos (`register=False` — não mexe no registro da OS no banco) + centroides, e recuperam as feições das OS que existem na pasta da base mas NÃO estão no completão (`_mode_batch`); o progresso carrega o **ETA** (`_notify`/`_scale_progress` e o sinal `progress = (generation, pct, mensagem, eta, total)`), com `_progress_wrapper` convertendo o ETA RESTANTE das APIs no **tempo total** esperado pelo HUD; workers `LimitesInspectWorker`, `LimitesImportWorker`, `LimitesExistingWorker` e `LimitesReloadWorker` (QRunnable) |
| `CarsPlugin` | Ferramenta CENTRAL para obter CARs a partir de arquivo ou pasta; aceita ZIP/RAR, PDF e vetores, exige a OS, identifica o CAR por nome/caminho ou tabela de atributos, importa sem apagar ou sobrescrever e oferece **ATUALIZAR** (uma OS) e **ATUALIZAR BASE** (todas as OS), usando a `VERRA_DATA` como fonte. Toda a saída vai ao Console global, sem painel local de execução. |
| `CarsService` | Serviço de descoberta, extração temporária de compactados, classificação de shapes/PDFs, assinatura binária, cópia idempotente e sincronização por comparação da `VERRA_DATA` para a `VERRA_Farmer`, sem mover dados para `Old`. |
| `CentroideService` (módulo) | Centroides das feições e enriquecimento público: `build(gdf, tool_key)` extrai o centroide de cada feição PRESERVANDO todos os atributos (`VectorLayerGeometry.centroids`); `enrich(centroides, tool_key, progress_cb)` consulta as TRÊS fontes (altimetria pela API pública + MALHA MUNICIPAL do IBGE e MALHA DE BIOMAS do IBGE, ambas OFFLINE) e devolve `MUNICIPIO`/`ESTADO`/`REGIAO`/`PAIS`/`BIOMA`/`ALTITUDE` (contador combinado das três fases; best-effort com contagem de vazios); `merge(talhoes, centroides)` devolve os talhões com os 6 campos; `split(centroides, consolidated_path, os_paths, os_field, tool_key)` grava o completão e um arquivo por OS — **somente na estrutura PRIVADA**; `summary(centroides)` devolve `n_centroides`/`n_altitude`/`n_localidade`/`n_regiao`/`n_bioma`. As constantes dos campos (`FIELD_MUNICIPIO`, `FIELD_ESTADO`, `FIELD_REGIAO`, `FIELD_PAIS`, `FIELD_BIOMA`, `FIELD_ALTITUDE`, `PUBLIC_FIELDS`) vivem aqui e são consumidas pelo `LimitesService` |
| `ResumoOsService` (módulo) | Planilha-resumo da base **PRIVADA**: `write(root, rows, tool_key)` regera `<VERRA_DATA>/resumo_os.xlsx` (aba `Resumo`) com **uma linha por OS** — `OS` (chave oficial como **TEXTO**, o zero à esquerda preservado), `ÁREA FINAL` (soma de `AREA_HA` do shape de LIMITES da OS, valor numérico), `ÁREA CONTROLE` (soma de `AREA_HA` do shape de ÁREAS DE CONTROLE da OS, valor numérico — vazia quando a OS não tem áreas de controle) e `ZM` (data em que as zonas de manejo da OS foram inseridas no sistema — `inserted_at` do registro `zonas_manejo` do banco, gravada como DATA `DD/MM/YYYY`); `rows` é `(OS, área final, área de controle, data)`, com as áreas podendo ser `None`; gravação ATÔMICA (`Workbook` do openpyxl em temporário + `os.replace`) e BEST-EFFORT — quando a data não vem do banco, a já gravada na planilha é PRESERVADA (`_read_dates`/`_parse_date`; a coluna da ZM é localizada pelo CABEÇALHO por `_date_column`, então a planilha antiga — 3 colunas — continua legível); `path(root)` devolve o caminho do arquivo. É chamado pelo `LimitesService._refresh_resumo` no fim de IMPORTAR/ATUALIZAR e de ATUALIZAR BASE (nunca no VALIDAR) |



---

## resources/ — Recursos Visuais

### resources/styles/
| Classe | Descrição |
|---|---|
| `Palette` | Paleta de cores com 6 níveis de profundidade (BG_DEEPEST → BG_SURFACE) + cores de acento ouro, sucesso, warning, perigo |
| `AppStyles` | Estilos QSS centralizados de todos os componentes, com métodos estáticos para botões, badges e logs HTML |
| `DarkCharcoalStyle` | Classe de compatibilidade legada com constantes e stylesheet global |

### resources/widgets/
| Classe | Descrição |
|---|---|
| `AppBar` | Barra superior com título da janela, toolbar de ações e botões de minimizar/maximizar/fechar (suporte a frameless) |
| `GroupDiv` | Container com título dourado e fundo escuro, suporta QVBoxLayout e QGridLayout |
| `SelectorGrid` | Grade de SimpleSelectors configurados por dicionário, suporta múltiplas colunas |
| `SimpleSelector` | Linha com label + QLineEdit + botão "..." para selecionar arquivo/pasta |
| `SimplePrimaryButton` | Botão primário com gradiente ouro (ações principais) |
| `SimpleSecondaryButton` | Botão secundário com fundo escuro e texto dourado |
| `SimpleDangerButton` | Botão de perigo com fundo vermelho escuro |
| `SimpleGhostButton` | Botão ghost (invisível, aparece no hover) |
| `SimpleRemoveButton` | Botão de remover com hover vermelho |
| `ToolGroup` | Grupo horizontal de ferramentas na toolbar, com botões de ícone + separador |
| `ToolSeparator` | Separador decorativo slim com fade dourado entre ToolGroups |
| `GridTree` | Árvore multicoluna genérica (indexada por chave) com cores por célula e widgets de ação por linha |
| `GridActionCell` | Container horizontal genérico para widgets de ação em uma célula de tabela/árvore |
| `GridButtonPanel` | Grade genérica de botões de ação configurados por dicionário (texto, estilo e tooltip) com sinal `clicked(key)` |
| `SimpleMenuButton` | Botão com popup de menu (dropdown) configurável por Dict |
| `CheckBoxSelectDialog` | Diálogo genérico de seleção múltipla por checkboxes (usa GridCheckBox), com `selected_keys` |
| `WorkspaceTab` | Aba customizada com fundo preto, canto superior direito arredondado e texto dourado centralizado |

### resources/
| Classe | Descrição |
|---|---|
| `IconManager` | Gerenciador de ícones do sistema; ícones default/por ferramenta (`get`, `get_tool_icon`), nativos do SO (`system_icon`) e tingidos (`folder_icon`/`colorized`) |

---

## utils/ — Utilitários

| Classe | Descrição |
|---|---|
| `ColorProvider` | Provedor de cores utilitário: níveis de log, tools, classes e pastas de estrutura (`folder_color`, `shade`) + paletas dinâmicas |
| `Preferences` | Gerenciador de preferências do usuário com persistência em `config/<APP_SLUG>_preferences.json` (`load_tool_prefs`, `save_tool_prefs` — merge —, `remove_tool_prefs` — remove chaves antigas —, `all_data`, `save_all`) |
| `StringUtils` | Fonte única da identidade da aplicação (`APP_NAME`, `APP_SLUG`, `APP_ID`) e catálogo de extensões |
| `FolderStructureUtil` | **Engine reutilizável das estruturas de pastas** (Contrato 7): cada subclasse declara `ROOT_NAME`, `STRUCTURE` (fonte única do conteúdo de UMA pasta-chave), `KEY_PREFIX`, `RESERVED_FOLDERS` e `BASE_FILES_DIR`; o engine deriva `FOLDER_NAMES`/`FOLDER_TEMPLATES`/`SPECIAL_FOLDER`/`SPECIAL_ENTRIES`/`SPECIAL_TEMPLATE` (`derive()`) e oferece `discover`, `is_reserved`, `extract_key`, `normalize_key`, `normalize_os_key`, `keys_match` (duas chaves são a MESMA pasta quando a normalizada é igual ou, sendo numéricas com letra opcional, quando os zeros à esquerda não diferenciam — `50` ≡ `050`, mas `169` ≠ `169A`; a saída canônica de OS numérica usa no mínimo três dígitos), `folder` (par EXATO primeiro e tolerante depois), `to_relative_path`, `resolve_path`, `collect_created` e `ensure_folder`. Define também os tipos de nó `BaseFile`/`Years` (+ `is_file_node`, `is_years_node`, `file_spec`) |
| `ProjectStructureUtil` | **Estrutura PÚBLICA (pasta-mãe `VERRA_Farmer`) — fonte única**: o dicionário `PROJECT_STRUCTURE` descreve TODA a estrutura (pastas aninhadas, a pasta de anos e futuros arquivos base) — tipos de nó `None` / `{...}` / `"arquivo"` / `BaseFile(...)` / `Years(...)`. Os acessores `DEFAULT_PROJECT_FOLDERS`, `PROJECT_FOLDER_TEMPLATES`, `DOCUMENT_YEARS_FOLDER`, `DEFAULT_YEARS` e `DOCUMENT_TEMPLATE` são derivados dele. Reúne também a descoberta da chave da OS (`discover_projects`, `is_year_folder`, `extract_os`, `normalize_os`, `same_os`, `project_folder`, `collect_created_data`) |
| `VeraDataStructureUtil` | **Estrutura PRIVADA (`<BASE_DADOS>/VERRA_DATA`, a pasta de backup geral)**: raiz resolvida por `root()` (env `AETHERIS_VERRA_DATA` → preferência `ProjectStructure.verra_data_folder` → `<pai da pasta-mãe>/BASE_DADOS/VERRA_DATA` → `DEFAULT_ROOT`); `Consolidado` é pasta RESERVADA (não é pasta de OS) e cada OS é uma pasta nomeada pela CHAVE canônica (parte numérica com no mínimo três dígitos) com o `STRUCTURE` (`Limites`/`ZM`/`Areas`/`Centroides`/`CARs`); helpers `consolidated_folder`, `os_folder`, `mode_folder`, `cars_folder`, `ensure_root_folders`, `ensure_mode_folder` e `ensure_cars_folder` |
| `MalhaLookup` | **Motor OFFLINE ponto → polígono em MALHAS públicas** (compartilhado pela `LocalidadeApi` e pela `BiomaApi`): `lookup(shape, longitude, latitude, fields, tool_key, source_label)` e `lookups(shape, points, fields, tool_key, progress_cb, source_label)` devolvem os ATRIBUTOS (normalizados) do polígono que CONTÉM cada ponto; agrupa os pontos em células de 0,5° (`CELL_DEGREES`), faz UMA leitura ESPACIAL por célula (`VectorLayerSource.read_geodataframe(..., bbox=...)`) + point-in-polygon LOCAL (`shapely.covers`), com cache de sessão por `caminho + campos`; CRS lido do `.prj` (malha projetada tem bbox/pontos transformados por `pyproj`); `plan_seconds(shape, points)` estima a fase e `clean_text(value)` normaliza (MAIÚSCULAS, sem acento, espaços → `_`); best-effort (`MALHA_*` no log quando a malha está ausente/sem os campos) |
| `PublicDataStructureUtil` | **Estrutura da BASE PÚBLICA (`<BASE_DADOS>/PUBLICOS`)**: raiz resolvida por `root()` (env `AETHERIS_PUBLIC_DATA` → preferência `ProjectStructure.public_data_folder` → `<pai da pasta-mãe>/BASE_DADOS/PUBLICOS` → `DEFAULT_ROOT`); `municipios_folders()`/`municipios_shape()` acham a MALHA MUNICIPAL (`IBGE_BR_Municipios_2025/BR_Municipios_2025.shp`, pasta do ANO mais novo) e `biomas_folders()`/`biomas_shape()` acham a MALHA DE BIOMAS (`IBGE_BIOMAS/lml_bioma_e250k_v20250911_A.shp`, shape mais novo) — atualizar a base pública é só trocar os arquivos em disco (env `AETHERIS_IBGE_MUNICIPIOS`/`AETHERIS_IBGE_BIOMAS` forçam um arquivo) |
| `VectorLayerProjection` | **CRS/reprojeção de camadas vetoriais**: `reproject_gdf(gdf, target_crs="EPSG:4326", tool_key)` **implementado** (GeoDataFrame — devolve CÓPIA, `ValueError` sem CRS), `is_geographic(gdf)` e `crs_epsg(gdf)` + `DEFAULT_CRS`; os métodos Qgs (`reproject_layer`, `ensure_crs`, `reproject_features`, `get_coordinate_info`…) seguem stubs |
| `AltimetriaApi` | **API pública de altimetria** (Open Topo Data — `api.opentopodata.org/v1/srtm90m`, sem chave): `elevations(points, tool_key, progress_cb)` devolve a elevação de cada ponto `(latitude, longitude)` na mesma ordem recebida; lotes de **100 pontos**, **1 chamada por segundo** e 2 retentativas; best-effort (`None` quando a API não cobre o ponto ou a consulta falha) |
| `LocalidadeApi` | **Localidade de um ponto pela MALHA MUNICIPAL do IBGE — 100% OFFLINE** (shape resolvido por `PublicDataStructureUtil.municipios_shape()`; motor `MalhaLookup`): `lookup(longitude, latitude, tool_key)` devolve `{"municipio", "estado", "regiao", "pais"}` do polígono que contém o ponto — `NM_MUN` → `MUNICIPIO` normalizado (maiúsculas, sem acento, espaços → `_`), `SIGLA_UF` → `ESTADO` (2 letras), `NM_REGIAO` → `REGIAO` (`NORTE`/`NORDESTE`/`CENTRO-OESTE`/`SUDESTE`/`SUL`) e `BRASIL` no país; `lookups(points, tool_key, progress_cb)` faz a lista OTIMIZADA por célula (0,5°); `plan_seconds(points)` estima a fase e `shape_path()` devolve o shape em uso; best-effort (campos vazios fora do Brasil ou sem malha) |
| `BiomaApi` | **Bioma de um ponto pela MALHA DE BIOMAS do IBGE — 100% OFFLINE** (shape resolvido por `PublicDataStructureUtil.biomas_shape()`; motor `MalhaLookup`): `lookup(longitude, latitude, tool_key)` devolve `{"bioma"}` do polígono que contém o ponto — `NM_BIOMA` → `BIOMA` normalizado (`AMAZONIA`, `CAATINGA`, `CERRADO`, `MATA_ATLANTICA`, `PAMPA`, `PANTANAL`); `lookups(points, tool_key, progress_cb)`; `plan_seconds(points)` e `shape_path()`; best-effort (campo vazio fora dos biomas mapeados ou sem malha) |
| `ProjectStructureSnapshot` | Scanner recursivo (pastas + arquivos) das pastas `OS_*`; grava tamanho (`sizes`) e data de última modificação (`modified`) por arquivo; ignora `~$*`, o próprio changelog e pastas/arquivos internos (`.git`, `__pycache__`, `.venv`, `node_modules`, `desktop.ini`…). `encode`/`decode` compactam o snapshot para o documento Firestore (gzip+base64) |
| `ProjectStructureChangeDetector` | **Detecção isolada**: compara snapshots e classifica criados/removidos/modificados, `renamed_files`, `moved_files`, `folder_renames` e `folder_moves` (validação por árvore + tamanho; pares não ambíguos) |
| `ProjectStructureChangelog` | Cria/atualiza `<pasta da OS>/11_AGROROBOTICA/OS_<numero>_CHANGELOG.DOCX` (python-docx) com um bloco por execução contendo as pastas/arquivos criados, removidos e modificados + a linha `Conferido por:` (operador recebido em `operator`); na primeira detecção da OS grava só "Primeira inicialização" (`first_run`); blocos em ordem decrescente (mais recente no topo) |
| `ProjectStructureSnapshot` (ignore) | Fora do snapshot: temporários `~$*` e qualquer `11_AGROROBOTICA/*_CHANGELOG.DOCX` — o próprio documento nunca conta como criado/removido/modificado |
| `OsReportGenerator` | Gera o **relatório da OS** a partir do TEMPLATE Word `core/template/MODELO_RELATORIO_OS.docx` (fonte do layout, pré-preenchido com os campos `{{chave}}`): `generate(values, os_folder, os_key, tool_key)` troca os campos no corpo, nas tabelas (inclusive aninhadas) e no cabeçalho/rodapé (remontando os runs quando o Word divide um campo) e salva em `<pasta da OS>/14_RELATORIOS/<TIPO>/OS_<chave>_<TIPO>_<AAAAMMDDHHMMSS>.DOCX` (`REPORTS_FOLDER`, `REPORT_TYPE = "Relatorio Geral Projeto"`, `report_folder`, `report_path`); as pastas do tipo são criadas se não existirem e, sem pasta de OS, a saída cai no temp do sistema |

---

## main.py — Ponto de Entrada

| Função | Descrição |
|---|---|
| `main()` | Ponto de entrada da aplicação. Garante que a raiz do projeto está no sys.path e chama BootStrap().run() |
