# Relatorio de excecoes dos CARs

- Gerado em: 09/12/2026 14:19:14
- Origem: `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer`
- Destino: `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\BASE_DADOS\VERRA_DATA`
- Regra de origem: ZIP/RAR original tem prioridade sobre shape solto.
- Duplicatas binariamente iguais sao consolidadas; arquivos diferentes nao sao duplicados.
- Areas de camadas poligonais sao calculadas pela uniao espacial das feicoes; feicoes sobrepostas nao sao somadas duas vezes.
- TerraID e `CAR_UISA_SHP` sao ignorados por nao representarem CAR individual.

## Resumo executivo

| Grupo | OSs envolvidas | Problema | Tratamento definido |
|---|---|---|---|
| 1 — sem `06_CAR` | 144, 169A, 169B, 181, 181A, 181B, 181C, 222, 230, 315 | OS sem CAR na origem | **OK — manter sem CAR** |
| 2 — vazias/sem CAR | 127, 133, 393 | Pastas vazias, técnicas ou sem CAR | **OK por enquanto** |
| 3 — somente PDF | 039, 050, 059, 068, 069, 106, 119, 132, 141, 154, 184, 189, 191, 196, 200, 201, 210, 214, 215, 220, 225, 232, 286, 302 | PDF sem shape | Sem ação neste momento |
| 4 — somente shape | 119, 141, 154, 171, 179, 200, 221, 232 | Shape sem PDF | Transferir shape válido para `VERRA_DATA` |
| 5 — CAR não identificado no shape | — | Falta ler/vincular o campo CAR | Reprocessar atributo/nome |
| 6 — PDF sem CAR | 039, 053, 068, 069, 106, 119, 141, 154, 169C, 182, 187, 196, 211, 232 | PDF sem identificação suficiente | Ignorar por enquanto |
| 7 — camadas ignoradas/reclassificadas | 119, 131, 141, 171 | TerraID, camada geral ou categoria não utilizada | Não importar |
| 8 — conflitos | 119, 140, 141, 167, 200 | Mais de um conteúdo para a mesma chave lógica | ZIP/RAR original vence |

## Resultado da importação desta execução

- Shapes importados/conferidos: `277`.
- PDFs importados: `0`.
- Arquivos já iguais: `1483`.
- Arquivos substituídos pela fonte original compactada: `0`.
- Shapes legados `OUTRA` removidos: `0`.
- Shapes sem CAR ignorados: `0`.
- PDFs sem CAR ignorados: `69`.
- Erros: `0`.

## Grupo 1 — OS sem `06_CAR`

**OSs:** 144, 169A, 169B, 181, 181A, 181B, 181C, 222, 230, 315

Classificação: **OK**. A origem não possui pasta CAR; nada deve ser transferido.

## Grupo 2 — pastas vazias, técnicas ou OS sem CAR

**Unidades:** `OS 127 / `01_FAZ_ITAQUERÊ (PIRAGUASSU)``, `OS 127 / `02_FAZ_JAQUELINE``, `OS 127 / `03_FAZ_NS_DO_CARAVAGGIO``, `OS 127 / `04_FAZ_RANCHO_ALEGRE``, `OS 127 / `05_FAZ_SANTO_ANTONIO_E_2_IRMAO``, `OS 127 / `06_FAZ_CEREAL_OURO``, `OS 127 / `07_FAZ_SITIO_ESTRELA``

Classificação: **OK por enquanto**. `TerraID` não é CAR; `CAR_UISA_SHP` também não é CAR individual. As OS 133 e 393 permanecem sem CAR até que novos dados sejam fornecidos.

## Grupo 3 — somente PDF

**Unidades:** `OS 039 / `antigo``, `OS 050 / `NAO_CLASSIFICADA``, `OS 059 / `__pycache__``, `OS 068 / `OK``, `OS 068 / `OUTROS``, `OS 069 / `NAO_CLASSIFICADA``, `OS 106 / `NAO_CLASSIFICADA``, `OS 119 / `CAR_FAZENDAS_FORA_PROJETO``, `OS 132 / `NAO_CLASSIFICADA``, `OS 141 / `141_01_TANGARA``, `OS 141 / `141_02_JURUENA_SAO_MARCELO``, `OS 154 / `01_ANTIGO``, `OS 184 / `NAO_CLASSIFICADA``, `OS 189 / `NAO_CLASSIFICADA``, `OS 191 / `03_SAO_JOAO``, `OS 191 / `04_SAO_JOSE``, `OS 191 / `05_SAO_SEBASTIAO``, `OS 196 / `NAO_CLASSIFICADA``, `OS 200 / `ENC_ Mapa KML e CAR - Celso Jose Minozzo``, `OS 201 / `02_FAZ_CAPAO_DO_VALE``, `OS 210 / `NAO_CLASSIFICADA``, `OS 214 / `NAO_CLASSIFICADA``, `OS 215 / `NAO_CLASSIFICADA``, `OS 220 / `FAZ_AGUAS_LINDAS``, `OS 220 / `FAZ_ASSU``, `OS 220 / `FAZ_PIQUIRI``, `OS 220 / `FAZ_TRES_IRMAOS``, `OS 225 / `NAO_CLASSIFICADA``, `OS 232 / `CAR``, `OS 286 / `NAO_CLASSIFICADA``, `OS 302 / `NAO_CLASSIFICADA``

Classificação: sem ação nesta etapa. Não existe shape válido correspondente na origem.

## Grupo 4 — somente shape

**Unidades:** `OS 119 / `00_SHP``, `OS 141 / `SHP_FAZENDA_CAR``, `OS 154 / `01_CAR_LIMITE_SHP``, `OS 154 / `02_CAR_LIMITE_SHP``, `OS 154 / `03_CAR_LIMITE_SHP``, `OS 154 / `04_CAR_LIMITE_SHP``, `OS 154 / `05_CAR_LIMITE_SHP``, `OS 171 / `FAZ_NOVALE_I``, `OS 171 / `FAZ_NOVALE_II``, `OS 171 / `FAZ_NOVALE_III``, `OS 171 / `FAZ_NOVALE_IV``, `OS 171 / `FAZ_NOVALE_RESERVA``, `OS 171 / `FAZ_NOVALE_V``, `OS 179 / `FAZ_LAMBARI_MT-5101001-119A28EA8A73430BA0497B3E11AD438F``, `OS 179 / `FAZ_SETE_LAGOAS_MT-5101001-0345B2005CE04764977E0374DCCE1A24``, `OS 200 / `FAZ_OSSANI_2_MT-5102637-4EEF1428A9EE4D95A61A438A848ECFF1``, `OS 200 / `FAZ_OSSANI_MT-5102637-1FAD2FDAE51A4A389DC8E6F51599EA06``, `OS 200 / `FAZ_PONTE_SERRADA_II_MT-5102637-41AD7F2008B14223B9280894187798E9``, `OS 200 / `FAZ_SAO_JOSE_1_MT-5102637-E3A509BCE5D84B4E82AAA8EF914A6CAA``, `OS 200 / `FAZ_SAO_JOSE_2_MT-5102637-BEC2DB9770954E5781C94B24E3D0627F``, `OS 200 / `FAZ_SAO_MATEUS_1_MT-5102637-B3CE2149BB744137BE78C4E27DA2C6BC``, `OS 200 / `FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF``, `OS 221 / `PI-2201150-0637F732E3484C68B5995669168FDFA4``, `OS 221 / `PI-2201150-9C651036190E46F393A3903135A966FC``, `OS 221 / `PI-2208908-1925BE220C4A44C0B0C543E8E6699407``, `OS 232 / `SHP``

Tratamento aplicado: transferir somente os shapes válidos. O CAR é obtido primeiro da tabela de atributos e, se ausente, do nome da pasta/arquivo. A OS 221, CAR `PI-2208908-1925BE220C4A44C0B0C543E8E6699407`, usa preferencialmente o recibo da tabela de atributos.

## Grupo 5 — shape sem CAR identificável

Nenhum shape válido permaneceu sem CAR após a leitura da tabela de atributos.

## Grupo 7 — camadas ignoradas ou fora do padrão CAR

### `camada_geral_car_uisa` — 1 ocorrência(s) — OSs: 131
- OS 131 / `SHP` — `SHP\CAR_UISA_SHP.shp`

### `categoria_nao_utilizada:OUTRA` — 4 ocorrência(s) — OSs: 141
- OS 141 / `SHP_FAZENDA_CAR` — `SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ JUBA (MATHOVY I)\20230118173110PM.shp`
- OS 141 / `SHP_FAZENDA_CAR` — `SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ MATHOVY\20230118173206PM.shp`
- OS 141 / `SHP_FAZENDA_CAR` — `SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ SAO MARCELO LTDA\20230118172931PM.shp`
- OS 141 / `SHP_FAZENDA_CAR` — `SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ VALE DO SEPOTUBA\20230118173020PM.shp`

### `pasta_terraid` — 8 ocorrência(s) — OSs: 119, 131, 171
- OS 119 / `00_SHP` — `00_SHP\15_CAR_SITIO_SAO_FRANCISCO\TerraID\20240821151007PM.shp`
- OS 131 / `SHP` — `SHP\01_FAZ GUANABARA GLEBA A\TerraID\20240311110557AM.shp`
- OS 131 / `SHP` — `SHP\02_FAZ GUANABARA GLEBA B\TerraID\20240311110431AM.shp`
- OS 171 / `FAZ_NOVALE_I` — `FAZ_NOVALE_I\TerraID\NOVALE_1.shp`
- OS 171 / `FAZ_NOVALE_II` — `FAZ_NOVALE_II\TerraID\NOVALE_II.shp`
- OS 171 / `FAZ_NOVALE_III` — `FAZ_NOVALE_III\TerraID\NOVALE_III.shp`
- OS 171 / `FAZ_NOVALE_IV` — `FAZ_NOVALE_IV\TerraID\NOVALE_IV.shp`
- OS 171 / `FAZ_NOVALE_V` — `FAZ_NOVALE_V\TerraID\NOVALE_V.shp`

## Cobertura de categorias

As categorias abaixo são reconhecidas como válidas:

`APP`, `AREA_IMOVEL`, `COBERTURA_SOLO`, `RESERVA_LEGAL`, `USO_RESTRITO`, `AREA_CONSOLIDADA`, `SERVIDAO_ADMINISTRATIVA`, `MARCADORES` e `CAR_COMPLETO`.

- OS 053 / `OUTROS` — faltantes na origem: `APP, USO_RESTRITO`
- OS 119 / `00_SHP` — faltantes na origem: `USO_RESTRITO`
- OS 141 / `SHP_FAZENDA_CAR` — faltantes na origem: `USO_RESTRITO`
- OS 154 / `01_CAR_LIMITE_SHP` — faltantes na origem: `APP, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 154 / `02_CAR_LIMITE_SHP` — faltantes na origem: `APP, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 154 / `03_CAR_LIMITE_SHP` — faltantes na origem: `APP, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 154 / `04_CAR_LIMITE_SHP` — faltantes na origem: `APP, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 154 / `05_CAR_LIMITE_SHP` — faltantes na origem: `APP, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 167 / `LIMITE` — faltantes na origem: `USO_RESTRITO`
- OS 169C / `FAZENDA_PIONEIRA_DARRO` — faltantes na origem: `APP, AREA_IMOVEL, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 171 / `FAZ_NOVALE_I` — faltantes na origem: `APP, USO_RESTRITO`
- OS 171 / `FAZ_NOVALE_II` — faltantes na origem: `APP, USO_RESTRITO`
- OS 171 / `FAZ_NOVALE_III` — faltantes na origem: `APP, USO_RESTRITO`
- OS 171 / `FAZ_NOVALE_IV` — faltantes na origem: `APP, USO_RESTRITO`
- OS 171 / `FAZ_NOVALE_RESERVA` — faltantes na origem: `APP, USO_RESTRITO`
- OS 171 / `FAZ_NOVALE_V` — faltantes na origem: `APP, USO_RESTRITO`
- OS 179 / `FAZ_LAMBARI_MT-5101001-119A28EA8A73430BA0497B3E11AD438F` — faltantes na origem: `USO_RESTRITO`
- OS 179 / `FAZ_SETE_LAGOAS_MT-5101001-0345B2005CE04764977E0374DCCE1A24` — faltantes na origem: `USO_RESTRITO`
- OS 182 / `MS-5005806-E0385C77D7F64D21B03FD3396E07590F` — faltantes na origem: `RESERVA_LEGAL, USO_RESTRITO`
- OS 183 / `PR-4122172-B23117FD7DC94D37A81D49997AB19277` — faltantes na origem: `APP, USO_RESTRITO`
- OS 186 / `SHP` — faltantes na origem: `USO_RESTRITO`
- OS 190 / `MG-3109303-656C3A8A0FFE4BC69494E352C89E134F` — faltantes na origem: `AREA_IMOVEL, USO_RESTRITO`
- OS 191 / `01_ALTO_ALEGRE` — faltantes na origem: `APP, USO_RESTRITO`
- OS 191 / `02_SAO_FRANCISCO` — faltantes na origem: `USO_RESTRITO`
- OS 192 / `CAR_SHP` — faltantes na origem: `APP, AREA_IMOVEL, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`
- OS 200 / `FAZ_OSSANI_2_MT-5102637-4EEF1428A9EE4D95A61A438A848ECFF1` — faltantes na origem: `USO_RESTRITO`
- OS 200 / `FAZ_OSSANI_MT-5102637-1FAD2FDAE51A4A389DC8E6F51599EA06` — faltantes na origem: `APP, RESERVA_LEGAL, USO_RESTRITO`
- OS 200 / `FAZ_PONTE_SERRADA_II_MT-5102637-41AD7F2008B14223B9280894187798E9` — faltantes na origem: `USO_RESTRITO`
- OS 200 / `FAZ_SAO_JOSE_1_MT-5102637-E3A509BCE5D84B4E82AAA8EF914A6CAA` — faltantes na origem: `APP, RESERVA_LEGAL, USO_RESTRITO`
- OS 200 / `FAZ_SAO_JOSE_2_MT-5102637-BEC2DB9770954E5781C94B24E3D0627F` — faltantes na origem: `APP, USO_RESTRITO`
- OS 200 / `FAZ_SAO_MATEUS_1_MT-5102637-B3CE2149BB744137BE78C4E27DA2C6BC` — faltantes na origem: `APP, RESERVA_LEGAL, USO_RESTRITO`
- OS 200 / `FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF` — faltantes na origem: `USO_RESTRITO`
- OS 201 / `01_FAZ_OLHOS_D_AGUA` — faltantes na origem: `USO_RESTRITO`
- OS 211 / `NOVOS CAR_FAZENDA QUE QUER ADICIONAR AO PROJETO` — faltantes na origem: `USO_RESTRITO`
- OS 221 / `PI-2201150-0637F732E3484C68B5995669168FDFA4` — faltantes na origem: `APP, RESERVA_LEGAL, USO_RESTRITO`
- OS 221 / `PI-2201150-9C651036190E46F393A3903135A966FC` — faltantes na origem: `APP, RESERVA_LEGAL, USO_RESTRITO`
- OS 221 / `PI-2208908-1925BE220C4A44C0B0C543E8E6699407` — faltantes na origem: `COBERTURA_SOLO, USO_RESTRITO`
- OS 229 / `GO-5204003-F3F43CFF4B6A495D90F7B0AFA5BED05F` — faltantes na origem: `APP, RESERVA_LEGAL, USO_RESTRITO`
- OS 232 / `SHP` — faltantes na origem: `APP, COBERTURA_SOLO, RESERVA_LEGAL, USO_RESTRITO`

## Grupo 8 — conflitos de conteúdo

**Total de chaves lógicas em conflito:** 15

### Conflito 1 — OS 119 — `119|00_SHP|GO-5203807-9EC8BB4BF1E94827A18BA44E1FD0D153|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5203807-9EC8BB4BF1E94827A18BA44E1FD0D153`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\01_CAR - 3 MARIAS - RECIBO - GO-5203807-9EC8BB4BF1E94827A18BA44E1FD0D153\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 546.7813 | `0717116b3a56a112` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\01_CAR - 3 MARIAS - RECIBO - GO-5203807-9EC8BB4BF1E94827A18BA44E1FD0D153\Area_do_Imovel\3_MARIA.shp` | `00_SHP\01_CAR - 3 MARIAS - RECIBO - GO-5203807-9EC8BB4BF1E94827A18BA44E1FD0D153\Area_do_Imovel\3_MARIA.shp` | 1 | 546.7813 | `4da83158dbbb3229` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 2 — OS 119 — `119|00_SHP|GO-5203807-D4DE80B05050439E9ABF4A9116332AB6|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5203807-D4DE80B05050439E9ABF4A9116332AB6`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\02_CAR - FAZENDA ÁGUA LIMPA - RECIBO GO-5203807-D4DE.80B0.5050.439E.9ABF.4A91.1633.2AB6 - RETIFICADO\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 4581.3326 | `ebeba40ba6aef696` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\02_CAR - FAZENDA ÁGUA LIMPA - RECIBO GO-5203807-D4DE.80B0.5050.439E.9ABF.4A91.1633.2AB6 - RETIFICADO\Area_do_Imovel\AGUA_LIMPA.shp` | `00_SHP\02_CAR - FAZENDA ÁGUA LIMPA - RECIBO GO-5203807-D4DE.80B0.5050.439E.9ABF.4A91.1633.2AB6 - RETIFICADO\Area_do_Imovel\AGUA_LIMPA.shp` | 1 | 4581.3326 | `c7ec871d728c8761` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 3 — OS 119 — `119|00_SHP|GO-5203807-F7100A292F644926A8EF8EE09168FFF8|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5203807-F7100A292F644926A8EF8EE09168FFF8`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\11_CAR - FAZENDA SANTA ELISA, SANTA ELISA I, SANTA ELISA II E SANTA IZABEL\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 3869.7625 | `5004e6b4909afb07` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\11_CAR - FAZENDA SANTA ELISA, SANTA ELISA I, SANTA ELISA II E SANTA IZABEL\Area_do_Imovel\FAZ_SANTA_ELISA.shp` | `00_SHP\11_CAR - FAZENDA SANTA ELISA, SANTA ELISA I, SANTA ELISA II E SANTA IZABEL\Area_do_Imovel\FAZ_SANTA_ELISA.shp` | 1 | 3869.7625 | `43bd7331a3bf8ce1` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 4 — OS 119 — `119|00_SHP|GO-5212204-27EE8AB345BA4BE1B80E5B985C39519D|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5212204-27EE8AB345BA4BE1B80E5B985C39519D`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\04_CAR - FAZENDA AUGUSTA I - RECIBO GO-5212204-27EE.8AB3.45BA.4BE1.B80E.5B98.5C39.519D\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 2094.8160 | `d37527e5e4693bb3` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\04_CAR - FAZENDA AUGUSTA I - RECIBO GO-5212204-27EE.8AB3.45BA.4BE1.B80E.5B98.5C39.519D\Area_do_Imovel\FAZ_AUGUSTA.shp` | `00_SHP\04_CAR - FAZENDA AUGUSTA I - RECIBO GO-5212204-27EE.8AB3.45BA.4BE1.B80E.5B98.5C39.519D\Area_do_Imovel\FAZ_AUGUSTA.shp` | 1 | 2094.8160 | `358f16eff4fc4ed6` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 5 — OS 119 — `119|00_SHP|GO-5212204-40007E9C6FDC4AEB9554756A6D5C4A94|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5212204-40007E9C6FDC4AEB9554756A6D5C4A94`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\06_CAR - FAZENDA CANAÃ - GO-5212204-40007E9C6FDC4AEB9554756A6D5C4A94 Ret13062022\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 6807.4189 | `5988aef510a4d164` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\06_CAR - FAZENDA CANAÃ - GO-5212204-40007E9C6FDC4AEB9554756A6D5C4A94 Ret13062022\Area_do_Imovel\FAZ_CANAA.shp` | `00_SHP\06_CAR - FAZENDA CANAÃ - GO-5212204-40007E9C6FDC4AEB9554756A6D5C4A94 Ret13062022\Area_do_Imovel\FAZ_CANAA.shp` | 1 | 6807.4189 | `ff6e85dfc986fb5c` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 6 — OS 119 — `119|00_SHP|GO-5212204-64DFC1367FB342109E9CEA6707D8DB3A|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5212204-64DFC1367FB342109E9CEA6707D8DB3A`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\05_CAR - FAZENDA AUGUSTA SOARES - RECIBO GO-5212204-64DF.C136.7FB3.4210.9E9C.EA67.07D8.DB3A\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 3909.1050 | `c2c8e3cc1d6ec8ef` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\05_CAR - FAZENDA AUGUSTA SOARES - RECIBO GO-5212204-64DF.C136.7FB3.4210.9E9C.EA67.07D8.DB3A\Area_do_Imovel\FAZ_AUGUSTA_SOARES.shp` | `00_SHP\05_CAR - FAZENDA AUGUSTA SOARES - RECIBO GO-5212204-64DF.C136.7FB3.4210.9E9C.EA67.07D8.DB3A\Area_do_Imovel\FAZ_AUGUSTA_SOARES.shp` | 1 | 3909.1050 | `1755f485270439fb` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 7 — OS 119 — `119|00_SHP|GO-5212204-D276EF680DDC44C38701637E239E029F|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5212204-D276EF680DDC44C38701637E239E029F`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\09_CAR - FAZENDA NOSSA SENHORA APARECIDA - RECIBO GO-5212204-D276EF680DDC44C38701637E239E029F\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 2252.8746 | `a49e6ef780fc498e` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\09_CAR - FAZENDA NOSSA SENHORA APARECIDA - RECIBO GO-5212204-D276EF680DDC44C38701637E239E029F\Area_do_Imovel\FAZ_NSA.shp` | `00_SHP\09_CAR - FAZENDA NOSSA SENHORA APARECIDA - RECIBO GO-5212204-D276EF680DDC44C38701637E239E029F\Area_do_Imovel\FAZ_NSA.shp` | 1 | 2252.8746 | `8af73c272dc61175` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 8 — OS 119 — `119|00_SHP|GO-5212204-D668BA4686EF4E2C9F1ED0E1FD98B54C|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `GO-5212204-D668BA4686EF4E2C9F1ED0E1FD98B54C`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\12_CAR - FAZENDA SANTA JOANA - RECIBO GO-5212204-D668BA4686EF4E2C9F1ED0E1FD98B54C\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 2369.5937 | `16c911312a8a3b6d` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_119_Mitre Agro\06_CAR\00_SHP\12_CAR - FAZENDA SANTA JOANA - RECIBO GO-5212204-D668BA4686EF4E2C9F1ED0E1FD98B54C\Area_do_Imovel\FAZ_SANTA_JOANA.shp` | `00_SHP\12_CAR - FAZENDA SANTA JOANA - RECIBO GO-5212204-D668BA4686EF4E2C9F1ED0E1FD98B54C\Area_do_Imovel\FAZ_SANTA_JOANA.shp` | 1 | 2369.5937 | `3dfaa1920f7162cb` | não | não |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 9 — OS 140 — `140|MT-5104609-B9780A4C8963466C99CB07D56E55AAEB|MT-5104609-B9780A4C8963466C99CB07D56E55AAEB|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `MT-5104609-B9780A4C8963466C99CB07D56E55AAEB`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_140_Gravatai\06_CAR\MT-5104609-B9780A4C8963466C99CB07D56E55AAEB\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 10351.7912 | `c192a608bf19285e` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_140_Gravatai\06_CAR\MT-5104609-B9780A4C8963466C99CB07D56E55AAEB\Area_do_Imovel\Area_do_Imovel.shp` | `MT-5104609-B9780A4C8963466C99CB07D56E55AAEB\Area_do_Imovel\Area_do_Imovel.shp` | 2 | 10351.7912 | `73a64f5faf1fbe1c` | não | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 10 — OS 141 — `141|SHP_FAZENDA_CAR|MT-5105176-CF5C1B2C17C54F1987A4009D3BDDBA9A|RESERVA_LEGAL`

- Categoria: `RESERVA_LEGAL`
- CAR: `MT-5105176-CF5C1B2C17C54F1987A4009D3BDDBA9A`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_141_MARFRIG\06_CAR\SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ JURUENA\Reserva_Legal.zip<br>C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_141_MARFRIG\06_CAR\SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ JURUENA\Reserva_Legal\Reserva_Legal.shp` | `Reserva_Legal.zip\Reserva_Legal.shp<br>SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ JURUENA\Reserva_Legal\Reserva_Legal.shp` | 2 | 16165.6818 | `f4ad548c7eac96f4` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_141_MARFRIG\06_CAR\SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ JURUENA\Reserva_Legal\Reserva_Legal_WGS.shp` | `SHP_FAZENDA_CAR\SHP_FAZENDA_CAR\FAZ JURUENA\Reserva_Legal\Reserva_Legal_WGS.shp` | 2 | 16165.6818 | `7a110b5d03a44cbc` | não | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 11 — OS 167 — `167|LIMITE|MT-5105259-5632563C9D634400B517632E76112F10|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `MT-5105259-5632563C9D634400B517632E76112F10`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\LOTE_06_SETOR_9.zip<br>C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\LOTE_06_SETOR_9\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp<br>LOTE_06_SETOR_9.zip\Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 180.4269 | `65f1586bf13ee455` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\LOTE_06_SETOR_9\Area_do_Imovel\LOTE_06_SETOR_9.shp` | `LIMITE\LOTE_06_SETOR_9\Area_do_Imovel\LOTE_06_SETOR_9.shp` | 2 | 180.4269 | `7b71a2119e437640` | sim | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 12 — OS 167 — `167|LIMITE|MT-5105259-629BFDDD441B468A8024727D66C30D85|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `MT-5105259-629BFDDD441B468A8024727D66C30D85`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\AGUA_SANTA_I.zip<br>C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\AGUA_SANTA_I\Area_do_Imovel.zip` | `AGUA_SANTA_I.zip\Area_do_Imovel.zip\Area_do_Imovel.shp<br>Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 2092.9132 | `121e6a685876306a` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\AGUA_SANTA_I\Area_do_Imovel\AGUA_SANTA_I.shp` | `LIMITE\AGUA_SANTA_I\Area_do_Imovel\AGUA_SANTA_I.shp` | 2 | 2092.9132 | `58bcb871d302492c` | sim | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 13 — OS 167 — `167|LIMITE|MT-5105259-6FE860759CFE4C0DBE20646D089442ED|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `MT-5105259-6FE860759CFE4C0DBE20646D089442ED`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\AGUA_SANTA_II.zip<br>C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\AGUA_SANTA_II\Area_do_Imovel.zip` | `AGUA_SANTA_II.zip\Area_do_Imovel.zip\Area_do_Imovel.shp<br>Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 578.1840 | `1545ed8d9b82cfbc` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_167_GGF\06_CAR\LIMITE\AGUA_SANTA_II\Area_do_Imovel\AGUA_SANTA_II.shp` | `LIMITE\AGUA_SANTA_II\Area_do_Imovel\AGUA_SANTA_II.shp` | 2 | 578.1840 | `03aa426666a95171` | sim | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 14 — OS 200 — `200|FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF|MT-5102637-F398A3671880417AA461674E841DBEEF|AREA_IMOVEL`

- Categoria: `AREA_IMOVEL`
- CAR: `MT-5102637-F398A3671880417AA461674E841DBEEF`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_200_Celso.Minozzo\06_CAR\FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF\Area_do_Imovel.zip` | `Area_do_Imovel.zip\Area_do_Imovel.shp` | 2 | 130.1571 | `c48de3f610c5a359` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_200_Celso.Minozzo\06_CAR\FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF\Area_do_Imovel\AREA_SAO_MATEUS_2.shp` | `FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF\Area_do_Imovel\AREA_SAO_MATEUS_2.shp` | 2 | 130.1571 | `6d236bfe59cc7ccf` | sim | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

### Conflito 15 — OS 200 — `200|FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF|MT-5102637-F398A3671880417AA461674E841DBEEF|COBERTURA_SOLO`

- Categoria: `COBERTURA_SOLO`
- CAR: `MT-5102637-F398A3671880417AA461674E841DBEEF`
- Fonte vencedora: **archive**; regra: ZIP/RAR original primeiro.

| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |
|---|---|---|---:|---:|---|---|---|
| archive | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_200_Celso.Minozzo\06_CAR\FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF\Cobertura_do_Solo.zip` | `Cobertura_do_Solo.zip\Cobertura_do_Solo.shp` | 2 | 130.1194 | `312876829c9669a7` | sim | sim |
| loose | `C:\Users\MatheusMartinelli\OneDrive - Agrorobotica Fotonica Em Certificacoes Agroambientais\VERRA_Farmer\OS_200_Celso.Minozzo\06_CAR\FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF\Cobertura_do_Solo\COBERTURA_SAO_MATEUS_2.shp` | `FAZ_SAO_MATEUS_2_MT-5102637-F398A3671880417AA461674E841DBEEF\Cobertura_do_Solo\COBERTURA_SAO_MATEUS_2.shp` | 2 | 130.1194 | `6288c40efc48c904` | sim | sim |

Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.
A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.

## Pastas CAR reais preexistentes fora do inventario atual

Estas pastas já existiam na `VERRA_DATA` e não foram removidas automaticamente porque possuem identificador real, mas não aparecem na leitura atual da origem. A decisão de excluir ou reconciliar deve ser manual.

| OS | Pasta CAR | Shapes | PDFs |
|---|---|---:|---:|
| 119 | `GO-5203807-D4DE.80B0.5050.439E.9ABF.4A91.1633` | 2 | 0 |
| 119 | `GO-5212204-27EE.8AB3.45BA.4BE1.B80E.5B98.5C39` | 3 | 0 |
| 119 | `GO-5212204-64DF.C136.7FB3.4210.9E9C.EA67.07D8` | 3 | 0 |

## Grupo 6 — PDFs sem CAR identificável

Classificação: **ignorar por enquanto**, conforme definido.

- OS 039 — 3 PDF(s): `Recibo de Inscrição no CAR Gironda II_ATUALIZADO.PDF`, `Recibo Inscrição CAR Gironda V_ATUALIZADO.PDF`, `Recibo Inscrição CAR_Gironda IV E VI_ATUALIZADO.PDF`
- OS 053 — 3 PDF(s): `A.S.A_FAZ_ENCANTO.pdf`, `Mapa_CAR.pdf`, `Recibo_CAR.pdf`
- OS 068 — 6 PDF(s): `CAR2Recibo do SIMCAR - Fazenda Santo Antônio do Paraíso I.pdf`, `Fazenda.Itaguassu em Antonio.João.MS.pdf`, `Fazenda.OUROPRATA.em.CARACOL.MS.pdf`, `GOVSicar - Consulta_Cristo_Rei_17_04_2024.pdf`, `Recibo do SIMCAR - Fazenda Santo Antônio do Paraíso.pdf`, `RECIBO-CAR_SANTO_ANTONIO_so_paraiso.pdf`
- OS 069 — 5 PDF(s): `CAR_CRISTO_REI.pdf`, `CAR_SANTO_ANTONIO_so_paraiso.pdf`, `Recibo do SIMCAR - Fazenda Santo Antônio do Paraíso I.pdf`, `Recibo do SIMCAR - Fazenda Santo Antônio do Paraíso.pdf`, `Sicar - Consulta_Cristo_Rei_17_04_2024.pdf`
- OS 106 — 1 PDF(s): `1682510904422.pdf`
- OS 119 — 3 PDF(s): `07_CAR - FAZENDA CATALÃO - Mitre_69,3340ha.pdf`, `08_CAR - FAZENDA CATALÃO - Tereza_592,2717ha.pdf`, `15_CAR - SÍTIO SÃO FRANCISCO E SÃO JOÃO DO ELDORADO.pdf`
- OS 141 — 4 PDF(s): `CAR - Recibo Mathovy_Atualizado.pdf`, `CAR.SIMCAR-Fazenda.Juba-30.03.2021_Atualizado.pdf`, `CAR.Simcar-Fazenda.Vale.do.Sepotuba-10.03.2021_Atualizado.pdf`, `CAR-MT33758.2017-FAZ.SAO.MARCELO-JURUENA_ATUALIZADO.pdf`
- OS 154 — 2 PDF(s): `01 CAR_ATUALIZADO_FAZ_ALEGRES_E_RIB_DOS_PAULAS_ESPLANADA21022019.pdf`, `01 CAR_ENVIADO_CLIENTE_FAZ_ALEGRES_E_RIB_DOS_PAULAS_ESPLANADA21022019.pdf`
- OS 169C — 1 PDF(s): `Faz_Pioneira_Demonstrativo_MT-5107065-DA3401D1A2754279BF4968EDA6813570.pdf`
- OS 182 — 1 PDF(s): `Demonstrativo_MS-5005806-E0385C77D7F64D21B03FD3396E07590F.pdf`
- OS 187 — 1 PDF(s): `faz são francisco, car.pdf`
- OS 196 — 1 PDF(s): `CAR - Agropecuária Missões Demonstrativo.pdf`
- OS 211 — 2 PDF(s): `CAR Araucária 250801.pdf`, `CAR Barrinha v250801.pdf`
- OS 232 — 34 PDF(s): `BARRADAINVERNADA_Demonstrativo_MG-3159803-1605FB8236944E68B308CEFFB1B0744B.pdf`, `BRASIL_Demonstrativo_MG-3159803-9507EF66CC3D4E6FB3F2CC1E8F634840.pdf`, `CABECEIRADOPEAO_Demonstrativo_MG-3129103-3EABFF2CEA134C52BAE5679945C0C3DF.pdf`, `CAMPOBELO1_Demonstrativo_MG-3159803-EFA379B663DC47498AAD75C82A430A19.pdf`, `CAMPOBELO2_Demonstrativo_MG-3159803-9F5E14EC808F47DEB751ADE2D04ADFF2.pdf`, `CAMPOBELO3_Demonstrativo_MG-3159803-C783854AD4E44FC3B748A26E7F999368.pdf`, `CAMPOBELO4_Demonstrativo_MG-3159803-E1CBB3E356EA4924A4FF00A24B09F7E2.pdf`, `FAROFA1_Demonstrativo_MG-3159803-9CD131736FCE471BA0703E1C30965D73.pdf`, `FAROFA2_Demonstrativo_MG-3159803-C8A1F98A64564FD591104F9836D08A42.pdf`, `FAROFA3_Demonstrativo_MG-3159803-D889DE81E4514880A67AFCCDA2580902.pdf`, `FAROFA4_Demonstrativo_MG-3159803-9507EF66CC3D4E6FB3F2CC1E8F634840.pdf`, `FLORESTA_Demonstrativo_MG-3159803-5CA6DABCF4084697B26E01BDBADD558C.pdf`, `GORDURA_Demonstrativo_MG-3159803-78127BD55062436FA08F2528FAF5D086.pdf`, `H3_Demonstrativo_MG-3159803-88AEDC691C2B4D34A68AC44236A733E5.pdf`, `MOEDA_Demonstrativo_MG-3159803-B39E427ADE72416E9A1D4F617740CBA3.pdf`, `MONTESIAOII_Demonstrativo_MG-3159803-BDE3C0D6B14B4910B083700BE2F27E6C.pdf`, `NAZARE_Demonstrativo_MG-3159803-63DFFE11B7484D879164A4018781A2C9.pdf`, `NOSSASENHORAAPARECIDAII_Demonstrativo_MG-3159803-0168635F401B406687DBECCD0EFED29A.pdf`, `NOSSASENHORAAPARECIDAV_Demonstrativo_MG-3159803-BCD6206CCBC5493286B28BFF3DCE694B.pdf`, `PASTINHO_Demonstrativo_MG-3159803-95408311CE054261BF53A8975AC79FDA.pdf`, `PATOS_Demonstrativo_MG-3159803-632BE6C8B30340F98AF9229D40EBAE89.pdf`, `PEAO_Demonstrativo_MG-3129103-BCD4E2FA9ACC40AF848D2420A39D0902.pdf`, `PEAOZINHO_Demonstrativo_MG-3129103-FAE3EACB42C44123BA94D266FA329BB0.pdf`, `PURANATA_Demonstrativo_MG-3129103-D00F2954C5A74D2C86458A4FC77A91D3.pdf`, `RETIRINHO_Demonstrativo_MG-3159803-C2C95A94FFE3408780AE59F473739762.pdf`, `SANTAFELICIDADEII_Demonstrativo_MG-3159803-A8F10805A8474E6B8BE6CA29BFFA1619.pdf`, `SANTAVITORIAI_Demonstrativo_MG-3159803-21BC029410F84E6685F719DAFC5469EF.pdf`, `SANTOSFORTES_Demonstrativo_MG-3129103-BE9C4A50A7D54900957E538C78EA2E07.pdf`, `SAOCARLOS_Demonstrativo_MG-3159803-ED8CE5522CE647A887BE03398C847035.pdf`, `SAOPAULOII_Demonstrativo_MG-3159803-D814F37461C84349A4A122BB05900E9E.pdf`, `SAOSEBASTIAOII_Demonstrativo_MG-3159803-9385F1CA1A834958ACD5D144FBB1AD6E.pdf`, `TIJUCANA_Demonstrativo_MG-3159803-66E759069A3F46A19986175581947E1F.pdf`, `VALEDOSONHO_Demonstrativo_MG-3159803-1E17A8715F2A40E3869A76F369158843.pdf`, `VALEENCANTADO_Demonstrativo_MG-3159803-D603A9C709F447C680E79DCC5B183EAF.pdf`

