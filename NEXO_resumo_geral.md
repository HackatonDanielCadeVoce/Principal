# NEXO — Resumo geral dos estudos e entregáveis

**Data da consolidação:** 12/12/2026.  
**Município piloto:** Pelotas/RS — código IBGE `4314407`.

## 1. Objetivo e conclusão principal

Foi investigada a possibilidade de combinar região, território, condições ambientais e registros de pessoas afetadas para desenvolver modelos preditivos de desastres em Pelotas.

**A viabilidade é parcial:** existem dados para organizar o histórico, mapear setores de risco, reconstruir eventos e testar estimativas municipais de impacto. Os experimentos ainda não demonstraram previsão operacional confiável de pessoas afetadas. Os ganhos ao acrescentar variáveis ambientais foram mistos.

O encadeamento definido para o projeto é:

**Ameaça prevista → território atingido → população exposta → vulnerabilidade e resposta → impacto estimado.**

## 2. Documentação e decisões técnicas

Foram analisados e atualizados os documentos de arquitetura do motor preditivo e de dados históricos. A avaliação estabeleceu que:

- Fenômeno ambiental, exposição populacional e impacto humano são problemas diferentes.
- População em área de risco não equivale a população efetivamente afetada.
- Desabrigados, desalojados, outros afetados e afetados por seca devem permanecer separados.
- Ausência de registro não comprova ausência de desastre; campos desconhecidos não devem virar zero.
- Previsões precisam usar informações disponíveis antes do evento; reconstruções posteriores devem ser identificadas como retrospectivas.
- Registros de vários municípios atingidos pelo mesmo episódio não são eventos independentes.

## 3. Dados adquiridos e auditados

| Base | Trabalho realizado e cobertura |
|---|---|
| Atlas Digital de Desastres | Download do snapshot 1991–2025: **76.190 registros nacionais**, **10.091 no RS** e **18 de Pelotas** |
| IBGE | Cadastro dos 497 municípios atuais do RS, regiões geográficas, população e área municipais de 2010/2022 e limite de Pelotas |
| SGB 2025 | Aquisição e análise de **11 polígonos de risco de inundação** de Pelotas |
| ERA5 via Open-Meteo | Séries diárias para os **24 municípios da região intermediária de Pelotas**: 1990–2025 no ponto local e 2012–2025 nos demais |
| Embrapa/UFPel/INMET | Download e conferência dos boletins de janeiro de 2023 e maio de 2024 |
| HidroSens/UFPel | Aquisição de **116.967 leituras do São Gonçalo** e **25.974 do Laranjal**, em parte de maio de 2024 |
| Cemaden e Defesa Civil RS | Consulta à documentação de indicadores de seca e de acesso a dados hidrometeorológicos; essas consultas não equivalem a séries integralmente integradas |

Foram preservados arquivos brutos, URLs, datas de aquisição e hashes SHA-256. As transformações e os resultados foram exportados em CSV e JSON.

### Histórico de Pelotas

Os 18 registros locais se distribuem em seis de estiagem/seca, seis de chuvas intensas, três de enxurradas, dois de vendavais/ciclones e um de inundação.

Não foram encontrados protocolos repetidos no recorte local. Entretanto, **seis registros apresentam todos os campos humanos zerados**, cuja interpretação ainda exige conferência das fichas originais.

Sete registros contêm códigos de setores censitários, incluindo **65 setores declarados em maio de 2024**. Esses vínculos foram extraídos, mas ainda não fornecem contagens de pessoas afetadas por setor nem comprovam inundação integral da área.

### Território e população em risco

Os 11 setores do SGB compreendem seis áreas de risco alto e cinco de risco muito alto. As estimativas somam **11.687 domicílios e 46.748 pessoas**. Em todos os setores, a estimativa de pessoas corresponde a quatro vezes o número de domicílios.

As geometrias são válidas e sua união ocupa aproximadamente 9,592 km². Foi produzido um [mapa dos setores de risco](reports/pelotas/territorio_pelotas.png). Esses números descrevem o mapeamento de 2025 e não representam atingidos observados na enchente de 2024.

## 4. Primeiro experimento: região e características municipais

Foram comparadas referências por tipo de desastre, taxas proporcionais à população e modelos Random Forest com tipo, mês, região e atributos municipais.

- **Treino:** 246 registros do RS entre 2018 e novembro de 2022, excluindo Pelotas.
- **Teste:** 1.412 registros de 2023–2025, dos quais quatro de Pelotas.
- **Alvos:** desabrigados e outros afetados, avaliados separadamente.

Os modelos subestimaram fortemente o evento local de maio de 2024. Uma referência proporcional à população estimou cerca de 146 desabrigados, contra 740 declarados. A floresta de contagens com região e território estimou aproximadamente cinco.

**Conclusão:** região, população e área municipal fornecem contexto, mas não representam a intensidade ambiental nem a exposição específica de cada evento.

Métodos e resultados: [primeiro relatório de viabilidade](NEXO_viabilidade_preditiva_Pelotas.md).

## 5. Segundo experimento: ambiente e pessoas afetadas

Foram cruzados **302 registros regionais nas datas cobertas pelas séries**, incluindo **16 de Pelotas**: dez de chuva/inundação/enxurrada e seis de estiagem/seca.

Foram calculados acumulados de chuva anteriores à data do evento e balanços de chuva menos evapotranspiração. A chuva do próprio dia ficou fora dos preditores. O balanço climático simples não foi apresentado como SPI, SPEI ou IIS.

O teste comparou uma referência proporcional à população e florestas com e sem variáveis ambientais:

| Grupo | Treino regional, excluindo Pelotas | Teste em 2023–2025 | Registros locais de teste |
|---|---:|---:|---:|
| Chuva/inundação | 87 | 84 | 4 |
| Seca | 67 | 34 | 1 |

O treino usa eventos de 2013 a novembro de 2022 e registros anteriores a dezembro de 2022. Também foi executada uma análise de sensibilidade excluindo linhas com todos os danos humanos zerados.

### Resultados em Pelotas

Erro absoluto médio — MAE, em pessoas, preservando os zeros declarados:

| Alvo | Modelo de contexto | Contexto + ambiente |
|---|---:|---:|
| Desabrigados | 223,6 | **187,1** |
| Desalojados | **224,7** | 603,6 |
| Outros afetados | 171.960,3 | **166.299,7** |
| Afetados por seca | **237.055,2** | 267.362,1 |

Acrescentar ambiente melhorou alguns resultados e piorou outros. A amostra local é pequena, e esses testes não comprovam generalização. Os dois experimentos usam recortes diferentes e suas métricas não devem ser comparadas diretamente.

No segundo experimento, o modelo ambiental estimou 135,6 desabrigados e 1.642,7 desalojados para maio de 2024, contra 740 e 720 declarados. Essas saídas são diagnósticas e não servem para dimensionar recursos.

Métodos, exemplos e resultados: [estudo ambiental e de impactos](NEXO_chuva_inundacao_seca_impactos.md).

## 6. Desastres priorizados e caminho de desenvolvimento

| Frente | Caminho proposto |
|---|---|
| **Chuvas intensas** | Consumir previsão meteorológica; combinar com chuva antecedente, relevo, impermeabilização e drenagem; estimar áreas atingidas e exposição |
| **Inundação gradual** | Prever níveis com sensores, vento e contribuição de montante; gerar mancha com terreno e conectividade; cruzar com população |
| **Estiagem e seca** | Integrar indicadores climáticos, solo, vegetação, reservatórios e abastecimento; estimar impactos sobre grupos dependentes desses recursos |

Para o MVP, foi recomendado começar por chuva intensa e inundação/alagamento como consequências territoriais, mantendo separadas a dinâmica lagunar e a drenagem urbana. Estiagem/seca permanece como outra frente de desenvolvimento. Essa priorização técnica não representa uma classificação oficial nem uma acurácia medida por ameaça.

## 7. Qualidade, limitações e verificações

- A reanálise não é uma previsão emitida antes do evento. As 24 consultas municipais correspondem a 23 pontos de grade distintos; não há resolução por bairro.
- Maio de 2024 apresentou 246,5 mm na reanálise do ponto consultado, enquanto o boletim local informa 317,1 mm em uma das medidas mensais. Locais e horários de acumulação diferem.
- Os sensores apresentam lacunas de até aproximadamente 13,45 horas no São Gonçalo e 10,65 horas no Laranjal. Unidades, referência vertical, valores extremos e mudanças de comportamento exigem auditoria.
- Os dados humanos são municipais e por protocolo, sem série diária correspondente. Não se repetiu uma mesma contagem de pessoas a cada leitura do sensor para criar amostras artificiais.
- Nos registros recentes de seca, o déficit climático antecedente coincide com afetados declarados de 912, 1.130 e 327.778 pessoas. O salto de 2023 exige validação semântica.
- A data administrativa pode ocorrer durante um episódio já em andamento. Acumulados anteriores a ela não demonstram antecedência preventiva.
- O Atlas consolidado pode conter revisões posteriores. Ainda faltam validação operacional independente, exposição por evento e referências hidrológicas compatíveis.

Os scripts de análise foram executados. Foram verificados hashes, junções, geometrias, janelas temporais, exclusão de Pelotas do treino, ausência de entradas humanas entre os preditores e consistência dos arquivos gerados. O primeiro experimento produziu 84 linhas de métricas e 112 saídas locais; o ambiental produziu 48 linhas de métricas e 78 saídas locais, considerando modelos, alvos e políticas de zeros.

## 8. Componentes de software presentes no projeto

Além dos estudos, a consolidação encontrou e inspecionou código de um protótipo com:

- API FastAPI e persistência SQLite para relatos, alertas, abrigos, missões, danos e recursos.
- Dashboard web e interface móvel PWA com código para sincronização offline.
- Motor de cenários com inundação conectada, indicador pluvial, indicador de seca e Monte Carlo.
- Componentes de vulnerabilidade, análise de mobilidade e alocação logística.
- Geração de links WhatsApp/SMS e fila de mensagens; links não comprovam envio ou entrega.
- Script de aquisição de grade altimétrica e suíte de testes da plataforma.

Referências: [API](backend/api.py), [orquestrador](prediction_engine/orchestrator.py), [dashboard](dashboard/index.html), [interface móvel](dashboard/mobile/index.html) e [testes da plataforma](tests/test_nexo_platform.py).

**Esta seção é um inventário do código presente.** A plataforma não foi reexecutada, implantada ou revalidada durante a elaboração deste resumo. A presença de simuladores e testes não constitui validação científica de suas saídas; cenários, parâmetros e dados demonstrativos precisam permanecer identificados.

## 9. Entregáveis e reprodução dos estudos

| Entregável | Arquivo ou diretório |
|---|---|
| Arquitetura e contratos do motor | [NEXO_motor_preditivo.md](NEXO_motor_preditivo.md) |
| Fontes históricas e definições de impactos | [NEXO_dados_historicos_impactos.md](NEXO_dados_historicos_impactos.md) |
| Primeiro estudo e resultados | [NEXO_viabilidade_preditiva_Pelotas.md](NEXO_viabilidade_preditiva_Pelotas.md) |
| Cruzamento ambiental e resultados | [NEXO_chuva_inundacao_seca_impactos.md](NEXO_chuva_inundacao_seca_impactos.md) |
| Auditoria e primeiro experimento | [pelotas_viabilidade.py](scripts/pelotas_viabilidade.py) |
| Aquisição ambiental e segundo experimento | [pelotas_ambiente_impactos.py](scripts/pelotas_ambiente_impactos.py) |
| Dados de Pelotas cruzados com ambiente | [eventos_pelotas_ambiente_impactos.csv](data/processed/pelotas/ambiental/eventos_pelotas_ambiente_impactos.csv) |
| Métricas dos experimentos | [Primeiro](reports/pelotas/metricas.csv) e [ambiental](reports/pelotas/ambiental/metricas_impactos.csv) |
| Reconstrução de maio de 2024 | [Gráfico](reports/pelotas/ambiental/reconstrucao_maio2024.png) |

Com os snapshots locais disponíveis:

```bash
python -m pip install -r scripts/requirements-pelotas.txt
python scripts/pelotas_viabilidade.py
python scripts/pelotas_ambiente_impactos.py
```

A opção `--download` permite adquirir fontes ausentes. Os manifestos registram a procedência; uma nova aquisição pode refletir atualização das fontes e requer nova conferência.

## 10. Próximos passos

1. Conferir os formulários originais e os critérios de pessoas afetadas, especialmente os zeros e os valores de seca de 2023.
2. Confirmar a malha dos setores declarados e obter população setorial e manchas observadas com data conhecida.
3. Harmonizar sensores, referências verticais, terreno, diques e drenagem.
4. Integrar previsões meteorológicas com horário efetivo de disponibilidade e preservar as versões utilizadas.
5. Validar ameaça, exposição e impactos separadamente, mantendo episódios completos fora do treino e avaliando também eventos extremos.

**Situação atual:** base histórica e ambiental organizada, cruzamentos e experimentos reproduzíveis, documentação atualizada e protótipo de software presente. A previsão operacional confiável de pessoas afetadas continua pendente de validação.
