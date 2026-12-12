# NEXO — Chuva intensa, inundação gradual, estiagem e pessoas afetadas

Verificação e cruzamentos executados em 12/12/2026. Complementa o [primeiro estudo de viabilidade](NEXO_viabilidade_preditiva_Pelotas.md).

**O cruzamento é possível e foi implementado para registros municipais.** A chuva e o balanço climático acrescentam descrição ambiental aos eventos. O histórico de sensores de maio de 2024 também está acessível. Isso ainda não fornece uma previsão validada de pessoas afetadas: faltam exposição espacial por evento, referências dos sensores, início físico dos episódios e conferência de categorias de impacto.

## 1. Fontes verificadas e função no projeto

| Fonte | Verificação nesta etapa | Utilidade e limite |
|---|---|---|
| Atlas 1991–2025 | Snapshot anterior reutilizado, preservando cada protocolo | Desabrigados, desalojados, outros afetados e afetados por seca são alvos distintos |
| ERA5 via Open-Meteo | Série diária de Pelotas, 1990–2025; séries dos demais municípios da região, 2012–2025 | Reconstrução de chuva e balanço climático; reanálise não é observação de pluviômetro nem previsão emitida antes do evento |
| Embrapa/UFPel/INMET | Boletins de janeiro de 2023 e maio de 2024 adquiridos | Conferência local; horários de observação diferem do dia civil |
| HidroSens/UFPel — ThingSpeak | Canais públicos São Gonçalo `2541390` e Laranjal `2544062`, consultados por dia em maio de 2024 | Evidência de acesso histórico; unidade, referência vertical e significado dos campos precisam ser confirmados |
| Cemaden Alerta-Secas | Plataforma e manual técnico consultados | IIS integra chuva, umidade do solo e vegetação; a série municipal histórica de IIS não foi exportada nesta etapa |
| Defesa Civil RS — rede hidrometeorológica | Documentação da API consultada | A consulta histórica descrita alcança apenas os últimos três meses; não resolve sozinha o histórico de 2024 |

Referências: [documentação da reanálise](https://open-meteo.com/en/docs/historical-weather-api), [boletins Embrapa](https://agromet.cpact.embrapa.br/estacao/boletim.php), [canal São Gonçalo](https://thingspeak.com/channels/2541390), [canal Laranjal](https://thingspeak.com/channels/2544062), [documentação de leitura ThingSpeak](https://www.mathworks.com/help/thingspeak/readdata.html), [Cemaden — indicadores de seca](https://www.gov.br/cemaden/pt-br/assuntos/noticias-cemaden/cemaden-disponibiliza-plataforma-alerta-secas-para-acompanhamento-de-secas) e [API Defesa Civil RS](https://sistemas.defesacivil.rs.gov.br/api-redehidrometeorologica).

O endpoint público testado do INMET não retornou leituras para o intervalo solicitado. Isso não demonstra ausência de dados na estação; a integração histórica precisa usar os arquivos oficiais ou uma forma de acesso documentada/autorizada. Os boletins locais e a reanálise permitiram continuar o estudo.

Na conferência mensal, maio de 2024 soma 246,5 mm na reanálise do ponto consultado, enquanto o boletim local informa 317,1 mm em `PR` e 327,2 mm em `PrAc`. Em janeiro de 2023, são 97,0 mm na reanálise, 84,8 mm no quadro-resumo `PR` e 71,0 mm em `PrAc`. A tabela diária desse boletim totaliza 84,4 mm em `PR`, divergindo do quadro-resumo. Locais, horários e definições de acumulação diferem; isso é conferência aproximada, não uma métrica de erro entre medidas equivalentes. Os totais mensais completos, que incluem dias posteriores ao evento, não foram usados como preditores.

## 2. Como o cruzamento foi feito

Chave principal: **código IBGE + protocolo + data do evento**. Cada registro conserva a data de registro administrativo e o COBRADE original. A ocorrência de maio de 2024 continua classificada como “chuvas intensas”; não foi automaticamente recodificada como inundação lagunar.

Para cada data `d`, foram calculados acumulados de chuva nos 1, 3, 7, 30, 90 e 180 dias **anteriores**, até `d−1`. A chuva do próprio dia foi armazenada separadamente como informação retrospectiva e fica fora dos modelos. O balanço climático é:

`B90 = soma(chuva − evapotranspiração de referência) nos 90 dias anteriores`

Esse balanço é um indicador climático simplificado. **Não é SPI, SPEI, IIS nem balanço completo da água no solo**; valor negativo também pode ser sazonal. SPI e SPEI exigem ajuste a uma distribuição climatológica e avaliação por época do ano. A anomalia de chuva frente à referência ERA5 1991–2020 foi produzida apenas para descrição local; essa referência contém anos posteriores aos eventos antigos e não entra nos modelos.

Em Pelotas foi usado o ponto urbano consultado em `−31,77; −52,34`, associado à grade devolvida pelo provedor. Nos outros municípios, o ponto é o centroide territorial. Isso não representa a média espacial municipal, uma microbacia ou a localização exata das pessoas. Coordenadas consultadas e efetivas estão nos arquivos de qualidade. Não se deve apresentar essa grade meteorológica como chuva por bairro/H3.

Também foi adquirido um ponto de chuva próximo a Porto Alegre para descrição auxiliar. Ele não representa toda a bacia contribuinte da Lagoa dos Patos e não substitui vazões ou precipitação média de bacia.

### Exemplos reais do cruzamento em Pelotas

| Data do evento no Atlas | Ameaça registrada | Chuva nos 3 dias anteriores, ERA5 | Balanço dos 90 dias anteriores, ERA5 | Impacto declarado |
|---|---|---:|---:|---|
| 29/01/2009 | Inundação | 27,4 mm | −221,0 mm | 538 desabrigados; 1.263 desalojados; 57.696 outros afetados |
| 29/10/2015 | Chuvas intensas | 12,4 mm | +484,0 mm | 257 desabrigados; 2.623 desalojados |
| 20/03/2020 | Estiagem/seca | 54,0 mm | −287,8 mm | 912 afetados por seca |
| 07/02/2022 | Estiagem/seca | 40,2 mm | −267,5 mm | 1.130 afetados por seca |
| 18/01/2023 | Estiagem/seca | 0,5 mm | −203,4 mm | 327.778 afetados por seca |
| 14/05/2024 | Chuvas intensas | 22,2 mm | +263,9 mm | 740 desabrigados; 720 desalojados; 104.000 outros afetados |

O sinal de déficit nos três registros recentes de seca é coerente com a hipótese ambiental, mas não demonstra que ele explique a contagem de pessoas. Os 327.778 afetados de 2023 precisam de conferência semântica com o FIDE. Não somamos esse campo aos “outros afetados”, pois há repetição entre categorias/derivações na seca.

Chover perto da data de um registro de seca não elimina os efeitos de meses de déficit. Da mesma forma, pouca chuva nos três dias anteriores à data administrativa de uma enchente não caracteriza ausência de ameaça: o evento pode ter começado antes, ter contribuição de montante ou outra dinâmica. A janela curta isolada é insuficiente para esses registros.

O [cruzamento completo de Pelotas](data/processed/pelotas/ambiental/eventos_pelotas_ambiente_impactos.csv) preserva 16 registros: dez de chuva/inundação/enxurrada e seis de estiagem/seca. Os zeros declarados continuam identificados, sem imputação de ausência como zero.

## 3. Como construir cada previsão

### A. Chuvas intensas e seus impactos

**Entradas:** previsões de chuva em 1/6/24/72 horas, chuva antecedente, umidade do solo, relevo, impermeabilização, drenagem e população territorializada. As janelas de 6/12/24/48 horas são horizontes candidatos a avaliar, não antecedências já demonstradas.

**Etapas propostas:** consumir previsão meteorológica externa; combinar chuva prevista com condição antecedente e capacidade de drenagem; estimar ameaça por unidade de contribuição; cruzar com moradores e equipamentos; estimar impactos humanos separadamente.

Começar com limiares locais e um baseline explicável. Treinar regressão logística ou árvores para ocorrência somente depois de obter observações de áreas atingidas e controles com cobertura conhecida. Ausência de protocolo no Atlas não fornece um dia negativo verificado.

Para pessoas, testar regressão de contagens, por exemplo Poisson ou binomial negativa, usando exposição prevista e intensidade como preditores. Desabrigados e desalojados exigem modelos/saídas separados. A população exposta não deve virar contagem automática de atingidos.

### B. Inundação gradual da lagoa e do canal

**Entradas:** níveis e tendências dos corpos hídricos, vazões/níveis de montante, vento previsto sobre a laguna, terreno, diques, passagens hidráulicas e população. Chuva apenas no ponto urbano de Pelotas não representa essa dinâmica. Há evidência local da influência conjunta de vento e descarga no [estudo dos sensores de 2024](https://static.even3.com/anais/996670.pdf).

**Primeiro modelo proposto:** persistência do nível como referência; depois modelo autorregressivo com variáveis externas, prevendo a variação de nível em 6/12/24 horas. Cada régua deve ter unidade e referência conhecidas. Vento deve ser decomposto em componentes, considerando a orientação e a extensão da laguna.

**Etapa espacial:** transformar nível previsto em cenário de inundação conectada, na mesma referência vertical do DEM; representar diques e barreiras; cruzar a mancha com população. Uma cota de régua não pode ser subtraída diretamente da altitude do terreno sem compatibilização.

**Limite atual:** os canais públicos fornecem dados, mas os campos têm rótulos incompletos, e a qualidade precisa ser auditada. O script preserva valores brutos e calcula medianas horárias localmente; não converte a metros nem produz profundidade. Leituras de maio de 2024 não foram usadas para treinar uma previsão de impacto municipal como se fossem vários eventos.

Foram adquiridas 116.967 leituras do São Gonçalo e 25.974 do Laranjal. O maior intervalo entre leituras é de aproximadamente 13,45 e 10,65 horas, respectivamente. No São Gonçalo, o campo chamado `nivel` contém valores brutos entre −480 e 356 e apresenta um salto inicial; no Laranjal, os campos têm nomes genéricos. Esses achados impedem assumir uma série homogênea em metros. A [auditoria dos sensores](reports/pelotas/ambiental/qualidade_hidrosens.json) conserva faixas, cobertura e metadados. As consultas mensais agregadas iniciais foram descartadas da análise por truncamento; a aquisição válida usa janelas diárias com menos de 8.000 leituras e agregação local.

![Reconstrução ambiental de maio de 2024](reports/pelotas/ambiental/reconstrucao_maio2024.png)

Há apenas um protocolo municipal correspondente nessa janela. Não se pode repetir “740 desabrigados” em cada hora e tratar essas linhas como amostras humanas independentes. Para prever crescimento dos impactos durante a cheia, precisamos de boletins de pessoas com horário, abrangência e definição constantes.

### C. Estiagem e seca

**Entradas:** chuva e evapotranspiração acumuladas, SPI/SPEI em escalas pertinentes, IIS, umidade do solo, vegetação, reservatórios e abastecimento. Acrescentar população rural, famílias dependentes de abastecimento emergencial e exposição agropecuária, conforme o impacto a prever.

**Primeiro modelo proposto:** persistência e tendência dos indicadores como referência; depois incorporar previsão climática para estimar agravamento na escala mensal. Os produtos de diagnóstico do mês encerrado não podem ser tratados como previsões anteriores àquele mês.

**Cruzamento humano:** usar o campo específico de afetados por seca, conferido com famílias efetivamente atendidas, localidades com interrupção de abastecimento e registros operacionais. Dano agrícola, área agroprodutiva atingida e pessoas sem água são alvos distintos. Os seis registros locais de seca, dos quais três têm todos os danos humanos zerados, não bastam para calibrar isoladamente um modelo local de impacto.

## 4. Estimativa territorial de pessoas

O encadeamento comum às três ameaças deve ser:

`ameaça prevista → exposição de pessoas → vulnerabilidade e resposta → impacto estimado`

Para inundação/alagamento, intersectar a mancha prevista com setores censitários e áreas residenciais, preservando totais populacionais. Para seca, selecionar a população e os sistemas de abastecimento dependentes do recurso afetado. Os 46.748 moradores estimados pelo SGB em setores de risco de inundação não são um denominador adequado para impactos de seca.

Os 65 setores declarados no Atlas em maio de 2024 podem ajudar a validar o território atingido após confirmar a versão da malha. Não informam quantas pessoas foram afetadas em cada setor e não podem ser usados como entrada conhecida antes do desastre.

## 5. Experimento regional de impactos

O teste compara uma taxa histórica média por tipo multiplicada pela população com duas florestas: contexto territorial e contexto acrescido de variáveis ambientais. Ambas preveem taxas, depois convertidas a pessoas pela população de 2010. Usa-se o mesmo conjunto de registros dentro de cada comparação.

Treino: 2013 a novembro de 2022, com registro anterior a dezembro de 2022, excluindo todos os eventos de Pelotas. Teste: 2023–2025. Os tipos de chuva e seca são separados. A categoria administrativa e o mês são condições informadas, não resultados de um classificador de ocorrência. Há 87 registros de treino e 84 de teste para chuva/inundação; 67 de treino e 34 de teste para seca. Pelotas tem quatro registros de chuva/inundação e apenas um de seca no teste.

Foram cruzados 302 registros regionais nas datas cobertas pelas séries; a avaliação usa o recorte acima. As 24 consultas municipais retornaram 23 pontos de grade distintos, sem campos diários ausentes de chuva ou evapotranspiração. Isso demonstra cobertura da reanálise, sem garantir representatividade espacial nem observação direta.

### Resultados em Pelotas

MAE em pessoas, preservando os zeros declarados:

| Alvo | Registros locais de teste | Taxa histórica × população | RF contexto | RF contexto + ambiente |
|---|---:|---:|---:|---:|
| Desabrigados, chuva/inundação | 4 | 217,5 | 223,6 | 187,1 |
| Desalojados, chuva/inundação | 4 | 415,2 | 224,7 | 603,6 |
| Outros afetados, chuva/inundação | 4 | 162.319,2 | 171.960,3 | 166.299,7 |
| Afetados por seca | 1 | 263.198,0 | 237.055,2 | 267.362,1 |

A informação ambiental melhora o resultado de desabrigados nesse pequeno recorte e piora o de desalojados. Para “outros afetados”, o modelo ambiental melhora em relação ao contexto, mas não supera a referência simples. Para seca, piora o teste local. **Não há ganho uniforme nem evidência de generalização confiável.**

No protocolo de maio de 2024, a floresta com ambiente estima 135,6 desabrigados contra 740 declarados; 1.642,7 desalojados contra 720; e 45.023,6 outros afetados contra 104.000. Para a seca de janeiro de 2023, estima 60.415,9 afetados contra 327.778 declarados. As saídas não devem dimensionar recursos; expõem lacunas de preditores e de qualidade dos alvos.

Fora de Pelotas, acrescentar ambiente altera o MAE de desabrigados de 14,2 para 15,0, o de desalojados de 116,6 para 135,9, o de outros afetados de 11.722,8 para 11.557,5 e o de seca de 15.990,6 para 15.894,2. Os ganhos regionais também são mistos. Excluir linhas com todos os danos humanos zerados mantém o mesmo padrão local: melhora de desabrigados/outros afetados e piora de desalojados/seca em relação ao contexto. A exclusão altera a população avaliada e não corrige comprovadamente os registros.

As features ambientais do teste terminam em `d−1`, mas provêm de reanálise consolidada posteriormente. O Atlas também é um snapshot revisado em 2026. Portanto, **o teste é retrospectivo e não mede desempenho operacional antecipado**, nem resolve o fato de o episódio físico poder preceder a data do protocolo.

Os [resultados completos](reports/pelotas/ambiental/metricas_impactos.csv), [saídas por evento de Pelotas](reports/pelotas/ambiental/predicoes_pelotas.csv) e [configuração e tamanhos dos recortes](reports/pelotas/ambiental/experimento.json) permitem comparar os modelos e a sensibilidade à exclusão de registros com todos os danos humanos zerados. Registros de municípios vizinhos atingidos por um mesmo episódio são correlacionados; suas contagens não são o tamanho amostral efetivo.

## 6. Próximas condições para previsão válida

| Frente | Próximo resultado concreto a obter |
|---|---|
| Chuva | Série de pluviômetros validada e armazenamento de previsões com instante efetivo de disponibilidade; rótulos locais de alagamento |
| Inundação gradual | Dicionário/calibração dos sensores, referência vertical, níveis anteriores a outros eventos, DEM e uma mancha datada |
| Seca | Série mensal municipal de indicadores e cadastro agregado de impactos no abastecimento; conferir o salto declarado de 2023 |
| Pessoas | Contagens por território/boletim, definições estáveis, distinção entre cumulativo e ocupação atual, vinculação de protocolos ao mesmo episódio |

Para previsões meteorológicas arquivadas, verificar a procedência de cada execução. A [documentação Single Runs](https://open-meteo.com/en/docs/single-runs-api) distingue inicialização de disponibilidade pública e descreve parte do histórico ECMWF como hindcasts. Não presumir que toda execução histórica reproduza o modelo e a informação realmente disponíveis naquele dia.

## 7. Reprodução

```bash
python -m pip install -r scripts/requirements-pelotas.txt
python scripts/pelotas_ambiente_impactos.py --download
# Depois da aquisição:
python scripts/pelotas_ambiente_impactos.py
```

O [script](scripts/pelotas_ambiente_impactos.py) mantém snapshots e SHA-256, respeita limites de consulta, verifica continuidade diária e possível truncamento dos sensores, gera os cruzamentos e executa os testes. A [lista de arquivos adquiridos](reports/pelotas/ambiental/fontes_adquiridas.json) registra URLs e datas. Os boletins e o manual foram adquiridos para consulta local; o quadro de [conferência mensal](data/processed/pelotas/ambiental/embrapa_conferencia_mensal.csv) explicita página, método e diferenças de medição.
