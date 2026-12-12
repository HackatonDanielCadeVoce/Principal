# NEXO — Dados históricos de desastres e impactos populacionais

## 1. Objetivo

Complementar o motor preditivo do NEXO com registros de desastres efetivamente ocorridos, impactos humanos, materiais e econômicos. A arquitetura deve ser nacionalmente replicável, com Pelotas (RS), código IBGE 4314407, como município piloto.

Distinguir três categorias: condições ambientais que provocam o desastre; população e infraestrutura potencialmente expostas; consequências efetivamente observadas. A última categoria fornece rótulos para treinamento e validação.

## 2. Catálogo de fontes

| Fonte | Dados | Granularidade | Prioridade | Situação |
|---|---|---|---|---|
| [Atlas Digital de Desastres](https://atlasdigital.mdr.gov.br/paginas/downloads.xhtml) | Eventos, danos humanos, materiais e econômicos | Município/evento | P0 | Snapshot 1991–2025 adquirido; 18 registros locais auditados inicialmente |
| [S2iD](https://s2id.mi.gov.br/) | Formulários de danos, protocolos, reconhecimento de calamidades | Município/evento | P1 | Acesso detalhado pode exigir autorização |
| [IBGE Censo 2022](https://www.ibge.gov.br/) | População, domicílios, idade e saneamento | Município e setor censitário, conforme produto | P0 | População e área municipais adquiridas; malhas e agregados setoriais pendentes |
| [SGB — Pelotas 2025](https://rigeo.sgb.gov.br/handle/doc/25531) | Polígonos de risco e estimativas de pessoas/domicílios | Setor de risco geológico | P0 | 11 polígonos adquiridos e auditados; não são manchas observadas por evento |
| [Pesquisa Especial sobre as Enchentes de 2024 — IBGE](https://www.ibge.gov.br/geociencias/informacoes-ambientais/estudos-ambientais/47278-pesquisa-especial-sobre-as-enchentes-de-2024-no-rio-grande-do-sul.html) | Consequências habitacionais e sociais | Conforme publicação | P1 | Cobertura detalhada de Pelotas a verificar |
| [Defesa Civil RS](https://www.defesacivil.rs.gov.br/) | Boletins, afetados, deslocados e abrigos | Município/data do boletim | P1 | Arquivo histórico e consistência a verificar |
| [Prefeitura de Pelotas](https://www.pelotas.com.br/) | Famílias atendidas, ocorrências, bairros, abrigos | Potencialmente bairro/endereço | P1 | Base estruturada não confirmada |
| [Copernicus EMS](https://mapping.emergency.copernicus.eu/) | Manchas de inundação e avaliação de danos | Raster/vetor por evento | P0 | Cobertura local a confirmar |
| [Copernicus Data Space](https://dataspace.copernicus.eu/) | Sentinel-1 e Sentinel-2 | Imagens por aquisição | P1 | Requer processamento e validação |
| [INMET](https://portal.inmet.gov.br/) | Meteorologia histórica | Estação/tempo | P0 | Séries locais a auditar |
| [Embrapa/UFPel — boletins](https://agromet.cpact.embrapa.br/estacao/boletim.php) | Dados diários e resumos mensais de estação | Estação/dia | P0 | Janeiro/2023 e maio/2024 adquiridos; definições e horários de acumulação preservados |
| [ERA5 via Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) | Chuva, evapotranspiração e vento históricos | Grade/tempo | P0 | Séries adquiridas para os 24 municípios da região; são reanálise, não previsão arquivada |
| HidroSens/UFPel | Leituras de sensores do São Gonçalo e Laranjal | Sensor/tempo | P1 | Maio/2024 adquirido de canais públicos; unidade, referência vertical e qualidade pendentes |
| ANADEM | Elevação do terreno | Raster | P0 | Referência vertical e cobertura a verificar |
| CadÚnico agregado | Vulnerabilidade socioeconômica | Conforme divulgação | P1 | Acesso e granularidade a verificar |

## 3. Atlas Digital de Desastres

A base nacional é candidata central para treinamento multievento. O snapshot adquirido nesta análise é `BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv`, com datas de evento entre 1991 e 2025. Pelotas foi filtrada pelo código IBGE, preservando a base nacional para comparação e treinamento. Versões futuras devem passar por nova auditoria.

### Variáveis a mapear

- Identificação: município, data, COBRADE, protocolo S2iD.
- Danos humanos: mortos, feridos, enfermos, desaparecidos, desabrigados, desalojados e outros afetados.
- Danos materiais: habitações danificadas e destruídas, instalações de saúde, escolas e infraestrutura.
- Danos econômicos: prejuízos públicos e privados.

Os nomes exatos das colunas e as definições devem ser obtidos no dicionário da versão baixada. Não somar categorias humanas sem verificar se são mutuamente exclusivas.

### Qualidade preliminar

A autoridade institucional e a abrangência nacional são vantagens. A completude e a precisão dos valores declarados variam por evento e município. A resolução municipal impede localizar diretamente pessoas afetadas em células H3. Ausência de registro não equivale à ausência de desastre.

## 4. Auditoria e integridade

1. Baixar arquivos originais e registrar URL, versão, data de aquisição, licença e SHA-256.
2. Inspecionar esquema, codificação, tipos, unidades e dicionário de dados.
3. Filtrar Pelotas e contabilizar eventos por ano e COBRADE.
4. Medir valores ausentes, zeros, duplicidades, inconsistências temporais e valores extremos por variável.
5. Identificar revisões do mesmo protocolo e distinguir boletins cumulativos de novos eventos.
6. Comparar registros municipais, estaduais e federais, preservando divergências e datas de referência.
7. Verificar cobertura meteorológica e espacial de cada evento.
8. Publicar relatório de qualidade e registrar quais eventos são elegíveis para cada modelo.

Não imputar zero a campos desconhecidos. Preservar dados brutos e registrar transformações. Dados pessoais de famílias devem permanecer protegidos, com acesso autorizado e finalidade definida conforme a LGPD.

## 5. Historical Disaster & Impact Store

```mermaid
flowchart TD
    A[Meteorologia e hidrologia históricas] --> D[Reconstrução de eventos]
    B[Topografia, população e infraestrutura] --> D
    C[Atlas, S2iD, Defesa Civil e satélites] --> D
    D --> E[Dataset de ocorrência]
    D --> F[Dataset espacial]
    D --> G[Dataset de impactos]
    E --> H[Treinamento e validação]
    F --> H
    G --> H
```

Integrar por município, intervalo temporal, tipo de desastre e identificador de evento. Manter relações entre múltiplas fontes sem presumir equivalência automática entre registros.

## 6. Datasets de treinamento

### A — Ocorrência de desastres

Unidade: município e janela temporal. Features: `municipality_id`, `date`, `rainfall_24h`, `rainfall_72h`, `water_level`, `wind_gust`, `disaster_type`. Target: `disaster_occurred`.

Rótulos positivos: Atlas e S2iD. Períodos sem registro são negativos incertos; selecionar controles com cobertura observacional adequada. Baseline: regressão logística; evolução: XGBoost.

### B — Extensão espacial

Unidade: célula H3 por evento e instante. Features: `h3_cell_id`, `event_id`, `elevation`, `slope`, `water_distance`, `rainfall`, `impervious_ratio`. Targets: `flooded_area_ratio`, `flooded`.

Rótulos: manchas observadas, imagens de satélite e levantamentos municipais. Áreas não observadas devem permanecer desconhecidas. Registrar horário de aquisição, resolução e qualidade da classificação.

### C — Impactos humanos e materiais

Unidade: município/evento, ou unidade menor somente quando houver observação correspondente. Features: `event_id`, `exposed_population`, `vulnerable_population`, `flooded_area`, `disaster_intensity`. Targets: `affected_population`, `displaced_population`, `shelter_population`, `damaged_buildings`, `economic_losses`.

Rótulos: Atlas, S2iD, Defesa Civil e registros municipais. Preservar a distinção entre desabrigados, desalojados e ocupação efetiva de abrigos. Para uso preventivo, as features precisam ser estimadas com informações disponíveis antes do evento, não com a mancha observada posteriormente.

## 7. Estimativa geográfica da população exposta

Cruzar setores censitários e manchas de inundação com PostGIS ou GeoPandas. Distribuir população para células H3 preferencialmente por ponderação dasimétrica, utilizando áreas residenciais ou edificações quando disponíveis.

$$E = \sum_i P_i F_i$$

Onde P_i é a população estimada da célula e F_i a fração populacional exposta. Na ausência de distribuição intraterritorial, a fração de área inundada pode servir como aproximação, explicitando a hipótese de distribuição uniforme.

População exposta não equivale à população efetivamente afetada. Comparar agregados municipais com registros oficiais, sem distribuir artificialmente os totais declarados como rótulos locais verdadeiros.

## 8. Validação e generalização

Estratégia: treinamento nacional, especialização regional e calibração local. Selecionar municípios comparáveis por características hidrológicas, climáticas e urbanas. Separar eventos inteiros e municípios entre treinamento e teste; evitar vazamento espacial e temporal. Usar previsões arquivadas quando disponíveis para backtesting operacional.

Métricas: precisão, recall e PR-AUC para ocorrência; IoU e recall espacial para manchas; MAE e erro por evento para impactos; Brier Score para probabilidades calibradas. Comparar com baselines simples. Não tratar milhares de células de uma única enchente como milhares de eventos independentes.

## 9. Estrutura de armazenamento

```text
data/
  raw/
    historical_disasters/{atlas_digital,s2id,defesa_civil}/
    historical_impacts/{human,material,economic,infrastructure}/
    historical_floods/{satellite,official_flood_maps}/
    historical_weather/
  processed/
    disaster_events.parquet
    disaster_impacts.parquet
    flood_footprints.parquet
    population_exposure.parquet
  training/
    event_prediction.parquet
    spatial_prediction.parquet
    impact_prediction.parquet
```

Cada registro processado deve preservar `source_id`, `source_record_id`, `event_id`, `observed_at`, `reported_at`, `ingested_at`, `quality_flags` e versão do processamento, quando aplicáveis.

## 10. Escopo do hackathon

- P0: adquirir e auditar Atlas, Censo, topografia, meteorologia e uma mancha histórica de 2024; reconstruir um evento; estimar exposição e comparar com impactos oficiais disponíveis.
- P1: integrar S2iD, boletins estaduais, pesquisa especial do IBGE, imagens Sentinel e registros municipais; construir datasets multievento.
- P2: treinar e calibrar modelos de impacto e demanda humanitária com validação independente.

## 11. Limitações e decisões pendentes

Uma auditoria inicial e um experimento com dados reais foram executados em 12/12/2026, documentados no [relatório de viabilidade de Pelotas](NEXO_viabilidade_preditiva_Pelotas.md). Foram adquiridos Atlas 1991–2025, cadastro regional IBGE, demografia municipal de 2010/2022, limite de Pelotas e setores de risco SGB 2025. As demais integrações continuam candidatas. A licença específica de reutilização, a consistência com fichas originais e a disponibilidade histórica das versões consolidadas ainda precisam de confirmação. O teste mediu estimativas condicionais de impacto com erro elevado; não validou previsão futura de inundação nem de demanda humanitária.

## 12. Resultados verificados em Pelotas

O Atlas adquirido contém 76.190 registros nacionais, 10.091 no RS e 18 em Pelotas. Localmente, há seis registros de seca/estiagem, seis de chuvas intensas, três de enxurradas, dois de vendaval/ciclone e um de inundação. Não há protocolos repetidos no recorte local; seis registros têm todos os campos humanos zerados, sem confirmação de que isso represente ausência real de impacto.

O protocolo de 14/05/2024 declara 740 desabrigados, 720 desalojados e 104.000 em “outros afetados”. Os campos permanecem separados. Sete registros locais contêm códigos de setores censitários, incluindo 65 setores em maio de 2024; a versão da malha e a semântica dessa declaração ainda precisam ser confirmadas. Esses vínculos não fornecem contagem de afetados por setor.

O SGB 2025 disponibiliza 11 setores de risco, com estimativas que somam 46.748 pessoas. Em todos, o campo de pessoas corresponde a quatro vezes o de domicílios; são estimativas territoriais de exposição ao risco, não rótulos observados de impacto de 2024. O mapeamento de 2025 não entrou nas features do teste histórico.

O [experimento reproduzível](scripts/pelotas_viabilidade.py) usa dados regionais de 2018–2022 para treinar e 2023–2025 para testar, mantendo Pelotas fora do treino. Com apenas quatro registros locais de teste, os modelos com região e atributos territoriais subestimaram fortemente maio de 2024. A conclusão e as [métricas](reports/pelotas/metricas.csv) justificam priorizar ameaça ambiental, exposição espacializada e qualidade dos rótulos antes de usar estimativas para dimensionar recursos.

## 13. Cruzamento com chuva, inundação gradual e seca

A [segunda etapa](NEXO_chuva_inundacao_seca_impactos.md) cruza 16 registros de Pelotas com acumulados ambientais anteriores à data de cada evento: dez registros de chuva/inundação/enxurrada e seis de seca/estiagem. O campo de afetados por seca fica separado de “outros afetados”, desabrigados e desalojados. O teste regional compara contexto com e sem variáveis ambientais, usando o mesmo recorte em cada comparação.

Nos registros locais de seca de 2020, 2022 e 2023, o balanço climático dos 90 dias anteriores é negativo, mas os afetados declarados são 912, 1.130 e 327.778, respectivamente. A associação ambiental é uma hipótese útil; o salto da contagem exige validação das fichas originais e dos critérios de impacto. Não somar as categorias repetidas para produzir novo total.

As leituras HidroSens de maio de 2024 têm correspondência com apenas um protocolo municipal de impacto. Sua frequência não aumenta o número de eventos humanos independentes. A data administrativa pode ocorrer durante uma cheia em andamento; dados anteriores a essa data não são necessariamente anteriores ao início físico do episódio. O [cruzamento completo](data/processed/pelotas/ambiental/eventos_pelotas_ambiente_impactos.csv) e o [script](scripts/pelotas_ambiente_impactos.py) preservam essas distinções.
