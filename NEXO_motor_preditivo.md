# NEXO — Motor de predição e inteligência preventiva

> Especificação técnica preliminar | Hackathon Pelotas Resiliente

## 1. Objetivo

Desenvolver um motor preditivo geoespacial multimodelo, replicável em diferentes municípios, inicialmente aplicado a Pelotas. O sistema deve transformar previsões ambientais, características territoriais e indicadores sociais em estimativas de ameaça, exposição, vulnerabilidade e impacto, subsidiando decisões preventivas da Defesa Civil e a preparação logística.

O motor distingue quatro problemas: prever o fenômeno ambiental; estimar sua propagação espacial; identificar pessoas e infraestrutura expostas; e estimar necessidades operacionais. Não é necessário desenvolver um modelo meteorológico próprio: o NEXO pode consumir previsões externas e concentrar sua inovação na modelagem territorial de impactos.

## 2. Arquitetura

```mermaid
flowchart TD
 A[Fontes ambientais, territoriais e sociais] --> B[Ingestão e controle de qualidade]
 B --> C[Feature Store geoespacial]
 C --> D[Modelo de inundação lagunar e fluvial]
 C --> E[Modelo de alagamento urbano]
 C --> F[Outros modelos especializados]
 D --> G[Motor de cenários e incerteza]
 E --> G
 F --> G
 G --> H[Motor de impacto territorial]
 H --> I[Dashboard e sugestões de alertas]
 H --> J[Preparação logística]
 K[Eventos históricos observados] --> L[Validação e calibração]
 G --> L
 L --> C
```

As fontes, os modelos e as interfaces devem ser desacoplados. Cada modelo possui requisitos próprios, versão, horizonte temporal e contrato de saída comum. O orquestrador executa apenas modelos cujos requisitos estejam satisfeitos.

## 3. Dados e fontes candidatas

| Categoria | Variáveis | Fonte potencial | Formato | Limitação principal |
|---|---|---|---|---|
| Meteorologia | Chuva, temperatura, vento, rajadas | INMET, Open-Meteo, Cemaden | Séries e grades | Resolução espacial, erros de previsão e lacunas |
| Hidrologia | Cota, vazão, tendência | ANA, CIEX/FURG, Defesa Civil | Séries temporais | Acesso, atualização e referência vertical |
| Topografia | Altitude, declividade | ANADEM | Raster | Erro vertical, representação de diques e microrelevo |
| Hidrografia | Rios, canais, bacias | ANA, IBGE, OSM | Vetor | Completude e conectividade |
| Risco histórico | Áreas suscetíveis e manchas observadas | SGB, SIG RS Água, Cemaden | Raster/vetor | Data, método, cobertura e distinção entre suscetibilidade e ocorrência |
| Demografia | População, idade, renda, saneamento | IBGE, CadÚnico agregado | Tabelas e polígonos | Defasagem e granularidade |
| Infraestrutura | Hospitais, UBS, escolas, abrigos | CNES, INEP, Prefeitura | Pontos/polígonos | Coordenadas, capacidade e funcionamento |
| Mobilidade | Vias, pontes, acessos | OSM, Prefeitura | Grafo/vetor | Atualização e acessibilidade durante eventos |
| Drenagem | Galerias, bombas, capacidade | SANEP | Vetor e séries | Disponibilidade pública não confirmada |
| Cobertura do solo | Vegetação, impermeabilização | Mapas de uso e cobertura do solo | Raster | Resolução e data de referência |
| Participativos | Ocorrências, fotos, localização | NEXO | Eventos | Viés de acesso, duplicação e verificação |

O catálogo reúne fontes candidatas. A auditoria inicial de Pelotas verificou Atlas, cadastro regional IBGE, demografia municipal, limite geográfico e setores de risco SGB 2025; o [relatório do piloto](NEXO_viabilidade_preditiva_Pelotas.md) delimita essa cobertura. As demais integrações, as licenças específicas e a qualidade para uso operacional continuam pendentes. Dados individualizados do CadÚnico não são requisito do MVP; priorizar dados agregados e proteção conforme a LGPD.

A [segunda etapa ambiental](NEXO_chuva_inundacao_seca_impactos.md) adquiriu chuva e evapotranspiração diárias ERA5 para os 24 municípios da região intermediária de Pelotas, dois boletins locais Embrapa/UFPel e dados brutos HidroSens de maio de 2024. A reanálise permite cruzamentos retrospectivos; os sensores ainda exigem confirmação de unidade, referência vertical e qualidade antes de alimentar o modelo físico. Essa aquisição não equivale a uma integração operacional de previsões.

## 4. Engenharia e qualidade dos dados

Preservar os formatos originais: rasters para campos contínuos, vetores para geometrias, séries temporais para sensores e previsões, grafos para mobilidade. Manter três camadas: dados brutos imutáveis, dados normalizados e features derivadas.

### 4.1. Alinhamento espacial

- Utilizar H3 resolução 9 (área média de aproximadamente 0,105 km²) como índice territorial; resolução 10 (0,015 km²) somente quando a qualidade dos dados justificar. Resolução 8 (0,737 km²) pode servir a visões regionais.
- Executar a simulação física na resolução nativa do raster, agregando resultados ao H3 posteriormente.
- Usar projeção métrica apropriada para áreas e distâncias; registrar CRS horizontal e referência vertical.
- Não confundir refinamento da grade com aumento real de precisão meteorológica.

| Variável | Operação |
|---|---|
| Elevação | Mínimo, média, percentis e distribuição |
| Declividade e HAND | Estatísticas zonais |
| Chuva | Amostragem ou interpolação justificada |
| População | Interseção e distribuição dasimétrica, preservando totais censitários |
| Infraestrutura | Interseção espacial e distância |
| Vias | Comprimento, conectividade e interseção com ameaça |
| Áreas de risco | Fração de sobreposição |
| Cobertura do solo | Fração por classe |
| Nível hídrico | Associação por corpo hídrico, não apenas proximidade |

### 4.2. Alinhamento temporal e integridade

Registrar `observed_at`, `issued_at`, `valid_at`, `ingested_at`, fonte, unidade, resolução, versão e flags de qualidade. Distinguir previsão de observação. Verificar duplicatas, lacunas, valores fisicamente implausíveis, dados obsoletos, geometrias inválidas e incompatibilidades de unidades e referências. Não substituir ausência de informação por zero. Imputações devem ser identificadas e justificadas; dados críticos ausentes podem bloquear um modelo.

### 4.3. Feature Store

| Grupo | Features propostas |
|---|---|
| Estáticas | `elevation_p10`, `mean_slope`, `hand_mean`, `water_distance`, `impervious_ratio`, `population`, `elderly_ratio`, `sgb_risk_overlap` |
| Dinâmicas | `rain_1h`, `rain_24h`, `rain_72h`, `water_level`, `water_level_trend`, `soil_moisture`, `wind_u`, `wind_v` |
| Futuras | `forecast_rain_6h`, `forecast_rain_24h`, `forecast_level_12h`, `forecast_wind_gust`, `forecast_issued_at`, `forecast_valid_at` |

Cada feature deve possuir proveniência, cobertura, validade e versão. Consultas históricas devem recuperar somente informações disponíveis no instante da previsão, evitando vazamento temporal.

## 5. Catálogo de modelos

| Ameaça | MVP ou baseline | Evolução |
|---|---|---|
| Inundação lagunar | Cota + terreno + conectividade | TELEMAC / HEC-RAS 2D |
| Inundação fluvial | HAND + nível hídrico | Chuva-vazão e hidrodinâmica |
| Alagamento urbano | Chuva + relevo + impermeabilização | EPA SWMM |
| Enxurrada | Chuva intensa + relevo | Modelo chuva-vazão |
| Vendaval | Rajadas + exposição | Modelo probabilístico de danos |
| Calor extremo | Temperatura + exposição térmica | Modelo microclimático |
| Estiagem | Déficit hídrico, SPI/SPEI | Balanço hídrico |
| Deslizamento | Declividade, chuva e solo | Estabilidade de encostas |

Priorizar inundação lagunar/fluvial e alagamento urbano em Pelotas. Esta é uma decisão de escopo, não uma classificação oficial municipal.

## 6. Modelo A — Inundação lagunar e fluvial

Aplicação inicial: Lagoa dos Patos, Canal São Gonçalo e corpos hídricos associados. Entradas: modelo digital de elevação (DEM), máscara de água, cota observada ou prevista, conectividade e, quando disponíveis, diques e condições de contorno.

A profundidade potencial é `D = max(0, H - Z)`, em que H é a altitude da superfície da água e Z a altitude do terreno. Somente pixels abaixo da cota e conectados hidraulicamente ao corpo hídrico devem ser classificados como inundáveis.

```python
import numpy as np
from scipy.ndimage import binary_propagation

def simulate_flood(dem, water_mask, water_level):
    valid = np.isfinite(dem)
    susceptible = valid & (dem <= water_level)
    seeds = water_mask & susceptible
    flooded = binary_propagation(seeds, mask=susceptible)
    depth = np.where(valid, np.where(flooded,
                     np.maximum(water_level - dem, 0), 0), np.nan)
    return flooded, depth
```

O algoritmo é um cenário estático de inundação conectada, não uma simulação hidrodinâmica. Não calcula velocidade, tempo de chegada, ruptura de diques ou drenagem. A cota da régua hidrológica deve ser convertida à mesma referência vertical do DEM; sem essa conversão, não executar previsão quantitativa de profundidade. Barreiras e passagens hidráulicas precisam ser representadas adequadamente. A máscara inicial deve ser validada para evitar ausência indevida de sementes.

Evolução: incorporar HAND (altura acima da drenagem mais próxima), modelos chuva-vazão, condições de vento e níveis previstos; posteriormente integrar TELEMAC ou HEC-RAS 2D com parceiros científicos. Em ambiente lagunar plano, HAND isoladamente não representa toda a dinâmica hídrica.

## 7. Modelo B — Alagamento urbano

O alagamento pluvial pode ocorrer independentemente de elevação lagunar. Variáveis: chuva em 1/6/24/72 horas, umidade antecedente, impermeabilização, depressões topográficas, declividade, capacidade de drenagem, bombas e nível dos canais.

Balanço simplificado:

$$V_{t+\Delta t}=\max(0,V_t+V_{entrada}-V_{saída})$$

$$V_{escoamento}=C\cdot P\cdot A$$

C é o coeficiente de escoamento, P a precipitação em metros e A a área em m². Exemplo hipotético: 60 mm sobre 100.000 m², C=0,69, geram 4.140 m³ de escoamento; se 2.500 m³ forem removidos, restam 1.640 m³ no balanço simplificado.

Sem dados de microdrenagem e calibração, apresentar apenas suscetibilidade ou excedente potencial, não profundidade ou probabilidade calibrada. Preferir unidades de contribuição hidrológica ao H3 para o balanço físico. Evoluir para SWMM com cadastro de galerias, bombas e condições de descarga.

## 8. Machine learning e abordagem híbrida

Construir dataset por célula e instante, com variáveis ambientais, territoriais e saídas dos modelos físicos. Rótulos devem vir de manchas observadas e registros verificados, com cobertura e data conhecidas. Ausência de observação não significa ausência de inundação.

- Regressão logística: baseline explicável.
- Random Forest, XGBoost ou LightGBM: relações não lineares em dados tabulares.
- LSTM: séries hidrológicas, se houver histórico suficiente.
- U-Net: segmentação de manchas em imagens, não previsão futura por si só.
- GNN: relações espaciais e propagação, como evolução de pesquisa.

A abordagem híbrida usa profundidade potencial, conectividade e outros resultados físicos como features de um modelo supervisionado. Calibrar probabilidades com eventos independentes. Não treinar e testar com células vizinhas da mesma enchente: isso gera vazamento espacial e métricas otimistas. A enchente de 2024 pode servir para reprodução retrospectiva, mas isoladamente não demonstra generalização.

## 9. Eventos compostos

Chuva intensa e elevação lagunar podem interagir: níveis elevados nos canais podem reduzir a capacidade de descarga urbana. O motor deve preservar a dependência entre ameaças, evitando somar probabilidades ou calcular médias arbitrárias. No MVP, usar regras explícitas de interação e cenários conjuntos; posteriormente incorporar modelos acoplados ou multivariados.

## 10. Motor de impacto territorial

Separar ameaça ambiental, exposição e vulnerabilidade. A ameaça descreve intensidade ou probabilidade; exposição identifica pessoas e ativos na área afetada; vulnerabilidade caracteriza limitações de resistência e recuperação.

Índice social proposto: `V_i = soma(w_k * v_ik)`, com variáveis normalizadas e pesos transparentes, sujeitos a validação. Usar indicadores de idade, renda, saneamento e mobilidade. Não usar vulnerabilidade social para alterar artificialmente a probabilidade física de inundação.

Com probabilidades calibradas por unidade espacial, a exposição esperada pode ser calculada como `E = soma(população_exposta_i * probabilidade_i)`. Exemplo fictício: 1.000 moradores, 60% expostos e probabilidade uniforme de 70% resultam em 420 pessoas esperadas sob essas hipóteses. Um índice de prioridade ponderado pela vulnerabilidade não é uma contagem de pessoas nem uma previsão de demanda.

### Infraestrutura e mobilidade

Representar a rede viária como grafo. Intersectar as arestas com a mancha de ameaça e simular penalização ou remoção de vias. Identificar comunidades potencialmente isoladas, alterações de acesso a hospitais e abrigos, pontos críticos e candidatos a posicionamento preventivo de suprimentos. Não tratar rotas simuladas como rotas seguras verificadas.

## 11. Incerteza

Executar cenários variando cotas, precipitação, erro altimétrico e parâmetros de escoamento. Preservar correlações espaciais e temporais quando conhecidas. A frequência de inundação de uma célula é `F_i = número de cenários inundados / número de cenários válidos`.

Essa frequência só pode ser interpretada como probabilidade real se o conjunto de cenários e o modelo forem devidamente calibrados. Caso contrário, comunicar como frequência de cenários. Mostrar intervalos de profundidade, sensibilidade, dados faltantes, horizonte e status experimental. Não confundir completude de dados com confiança estatística.

## 12. Contrato de saída

```json
{
  "municipality_id": "4314407",
  "territory_id": "h3_cell_id",
  "hazard_type": "lagoon_flood",
  "model_id": "connected_flood",
  "model_version": "0.1.0",
  "issued_at": "2026-12-12T12:00:00Z",
  "valid_at": "2026-12-13T00:00:00Z",
  "forecast_horizon_hours": 12,
  "hazard": {
    "scenario_inundation_frequency": 0.78,
    "calibrated_probability": null,
    "estimated_depth_m": 0.65
  },
  "exposure": {"population": 320, "buildings": 112, "critical_facilities": 2},
  "vulnerability": {"social_index": 0.81},
  "impact": {"priority": "high"},
  "quality": {"data_completeness": 0.92, "validation_status": "experimental"},
  "status": "simulated"
}
```

Valores fictícios. Em produção, incluir identificadores de fontes, cenários, cobertura, método de agregação e referência vertical.

```python
from typing import Protocol

class HazardModel(Protocol):
    model_id: str
    version: str
    hazard_type: str
    def required_features(self) -> list[str]: ...
    def validate_inputs(self, features): ...
    def predict(self, features, horizon): ...
```

## 13. Pipeline operacional

1. Ingerir previsões meteorológicas e observações hidrológicas.
2. Validar dados, referências, horários e unidades.
3. Atualizar features e selecionar modelos executáveis.
4. Executar cenários para horizontes de 6, 12, 24 e 48 horas, conforme disponibilidade.
5. Agregar resultados e cruzar com exposição e vulnerabilidade.
6. Persistir resultados versionados e comparar com execuções anteriores.
7. Encaminhar sugestões de alertas e preparação logística para revisão humana.

Cadência inicial proposta: meteorologia a cada hora; hidrologia a cada 15 minutos quando disponível; execução horária ou sob demanda; dados estáticos conforme publicação; recalibração após eventos validados. A frequência depende das fontes e dos limites de acesso.

## 14. Validação científica

Realizar backtesting com previsões arquivadas e dados disponíveis antes de cada evento. Se apenas observações posteriores estiverem disponíveis, classificar o teste como reconstrução retrospectiva, não previsão operacional. Separar eventos completos e regiões no treinamento e teste. Comparar mapa estático, modelo físico e modelo híbrido.

| Métrica | Finalidade |
|---|---|
| IoU | Sobreposição da mancha prevista e observada |
| Recall | Fração das áreas atingidas identificadas |
| Precisão | Fração das áreas previstas efetivamente atingidas |
| F1 | Equilíbrio entre precisão e recall |
| Brier Score | Avaliação de probabilidades |
| MAE | Erro de nível ou profundidade |
| Lead time | Antecedência útil |
| Taxa de falsos alarmes | Avaliação operacional de alertas |

Avaliar apenas áreas com observação válida, distinguir água permanente de inundação e registrar diferenças entre horários de previsão e aquisição das manchas. Definir critérios de aceitação com especialistas antes do uso operacional.

## 15. Estrutura de software

```text
prediction_engine/
  ingestion/          # meteorologia, hidrologia, topografia, censo, histórico
  preprocessing/      # alinhamento espacial/temporal, qualidade
  feature_store/      # estáticas, dinâmicas, previsões
  models/
    base.py
    flood/            # connected_flood, HAND, híbrido
    urban_flood/      # runoff, suscetibilidade
    wind/
    heat/
  simulation/         # cenários, Monte Carlo, incerteza
  impact/             # população, vulnerabilidade, infraestrutura, grafos
  validation/         # backtesting, métricas, calibração
  orchestrator.py
```

Stack: Python, NumPy, SciPy, Pandas/Polars, GeoPandas, Rasterio, Xarray, Shapely, H3, PostgreSQL/PostGIS, NetworkX, scikit-learn, XGBoost e SHAP. Expor resultados por FastAPI; visualizar com React/TypeScript e MapLibre GL JS.

## 16. Escopo do hackathon

### P0 — Núcleo funcional

- [ ] Importar topografia, hidrografia e áreas de risco de Pelotas.
- [ ] Construir malha H3 e integrar indicadores censitários.
- [ ] Consumir dados meteorológicos.
- [ ] Implementar inundação conectada com cotas de cenário.
- [ ] Implementar indicador de suscetibilidade pluvial.
- [ ] Estimar população e infraestrutura expostas.
- [ ] Visualizar cenários e limitações no dashboard.

### P1 — Diferenciais

- [ ] Integrar níveis hidrológicos, se referência vertical e acesso forem confirmados.
- [ ] Executar cenários de incerteza.
- [ ] Comparar com manchas observadas de 2024, se disponíveis.
- [ ] Analisar isolamento de comunidades por grafos.
- [ ] Incorporar eventos compostos e indicadores de qualidade.

### P2 — Evolução

- [ ] ML supervisionado multievento e calibração probabilística.
- [ ] Integração hidrodinâmica e modelagem de microdrenagem.
- [ ] Assimilação de sensores e novos modelos de ameaças.
- [ ] Validação científica e operacional com instituições locais.

## 17. Dashboard e demonstração

Permitir seleção de ameaça, horizonte, cenário e camada (ameaça, exposição, vulnerabilidade, prioridade e qualidade). Exibir horário de emissão, validade, fonte, status experimental e incerteza. O gestor deve poder explorar regiões prioritárias, revisar sugestões de alertas e encaminhar resultados ao módulo logístico.

Demonstração: utilizar geografia real de Pelotas, variar a cota hídrica de um cenário, recalcular a mancha conectada, estimar população e equipamentos expostos, analisar acessibilidade e transferir as prioridades ao módulo de preparação de recursos. Distinguir explicitamente dados reais, entradas hipotéticas e resultados simulados.

## 18. Limitações e decisões pendentes

Esta especificação descreve uma proposta de arquitetura; o motor ambiental completo ainda não foi implementado e validado. A [auditoria e o experimento de Pelotas](NEXO_viabilidade_preditiva_Pelotas.md), executados em 12/12/2026, verificaram Atlas, cadastro regional, demografia municipal, limite geográfico e setores de risco SGB 2025. Também mediram o desempenho de estimativas condicionais de impacto, que subestimaram fortemente os eventos locais. Esse experimento não valida previsão de inundação. Hidrologia, referências altimétricas, drenagem, diques e manchas históricas ainda precisam de verificação. H3 resolução 9, horizontes, cadências, modelos e prioridades são escolhas preliminares. Pesos sociais e limiares de alerta exigem validação institucional. O NEXO deve apoiar decisões da Defesa Civil, sem emitir autonomamente ordens de evacuação ou substituir alertas oficiais.

O diferencial central é conectar modelagem física, engenharia de dados, incerteza e impacto humano em um motor modular, capaz de evoluir de cenários explicáveis para previsões calibradas sem reconstruir toda a plataforma.

## 19. Evidências do piloto de Pelotas

- Atlas 1991–2025: 18 registros locais, sendo dez ligados a chuvas/inundações/enxurradas; seis registros têm todos os campos humanos zerados.
- Setores SGB 2025: 11 polígonos válidos, com soma de estimativas de 46.748 pessoas e 11.687 domicílios em risco. Esses campos não são contagens de atingidos em 2024.
- O Atlas contém códigos de setores censitários em sete registros locais, incluindo 65 setores declarados em maio de 2024. São vínculos territoriais a validar, sem contagens de afetados por setor.
- Teste de transferência: treino regional anterior a 2023, excluindo Pelotas; teste em quatro registros locais de 2023–2025. Região e demografia, isoladas das variáveis ambientais, não produziram desempenho operacional aceitável para o evento de maio de 2024.
- Implementação reproduzível: [script de auditoria e experimento](scripts/pelotas_viabilidade.py). Dados, métodos, métricas e próximos passos estão no [relatório de viabilidade](NEXO_viabilidade_preditiva_Pelotas.md).

## 20. Cruzamento ambiental e humano

O [estudo de chuva, inundação gradual e seca](NEXO_chuva_inundacao_seca_impactos.md) acrescenta acumulados de chuva e balanço climático aos 16 registros locais dessas ameaças. Compara modelos de impacto com e sem ambiente, preservando os alvos separados e Pelotas fora do treino. O [script ambiental](scripts/pelotas_ambiente_impactos.py) também reconstrói parte de maio de 2024 com os sensores públicos, sem converter campos brutos a profundidade nem repetir a contagem municipal de pessoas como rótulo horário.

O próximo passo preventivo exige previsões com instante efetivo de disponibilidade, exposição espacial por evento e rótulos humanos conferidos. Para a inundação gradual, acrescentar níveis/vazões de montante e vento sobre a laguna; para seca, incorporar indicadores calibrados e impactos específicos no abastecimento. O balanço simples de chuva menos evapotranspiração não deve ser apresentado como SPI/SPEI ou IIS.
