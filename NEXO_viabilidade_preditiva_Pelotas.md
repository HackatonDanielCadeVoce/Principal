# NEXO — Viabilidade preditiva em Pelotas: auditoria e teste com dados reais

Análise executada em 12/12/2026, a partir de [Motor preditivo](NEXO_motor_preditivo.md) e [Dados históricos e impactos](NEXO_dados_historicos_impactos.md). Código e resultados são locais e reproduzíveis; nenhum registro sintético foi utilizado.

Este documento registra o primeiro experimento, sem variáveis ambientais. A etapa seguinte adquiriu séries meteorológicas e sensores históricos e está descrita em [Chuva, inundação gradual, seca e impactos](NEXO_chuva_inundacao_seca_impactos.md). Os resultados e as limitações de cada experimento devem ser interpretados no respectivo recorte.

**Resultado: viabilidade parcial.** Há dados reais para organizar o histórico, representar territórios de risco e testar estimativas municipais de impacto. O experimento executado não validou previsão operacional de pessoas afetadas. Região, população e área municipal, sem intensidade ambiental e exposição ao evento, subestimaram fortemente os impactos de Pelotas. Isso limita os modelos testados e este conjunto de variáveis; não demonstra impossibilidade de construir um modelo melhor.

## 1. Dados adquiridos e cobertura

| Camada | Evidência obtida | Uso permitido pela evidência |
|---|---|---|
| Histórico nacional | Atlas 1991–2025, versão `v1.1_2026.08.06`: 76.190 registros e 70 colunas | Auditoria, treinamento e comparação de impactos declarados |
| Histórico estadual | 10.091 registros no RS, de todas as ameaças | Base de transferência regional; registros não equivalem a episódios independentes |
| Histórico local | 18 registros de Pelotas, entre 1995 e 2025 | Análise local; amostra pequena para treinamento exclusivo |
| Região | Cadastro IBGE dos 497 municípios atuais do RS | Junção por código IBGE e identificação das regiões imediata e intermediária |
| Território municipal | Limite geográfico de Pelotas em GeoJSON | Recorte e controle de geometrias |
| Demografia de referência | Censo 2022: 325.685 moradores, área de 1.608,78 km² | Contexto atual e denominador de referência, sem inserção no treinamento histórico |
| Demografia anterior ao treino | Censo 2010: população e área municipal | Preditores disponíveis antes dos eventos testados |
| Territórios de risco | SGB 2025: 11 polígonos e estimativas de pessoas/domicílios | Mapa atual de risco e priorização territorial, sem uso como mancha observada de 2024 |

Fontes: [Atlas e downloads oficiais](https://atlasdigital.mdr.gov.br/paginas/downloads.xhtml), [IBGE Localidades](https://servicodados.ibge.gov.br/api/v1/localidades/estados/43/municipios), [Censo 2022 — SIDRA 4714](https://sidra.ibge.gov.br/tabela/4714), [Censo 2010 — SIDRA 202](https://sidra.ibge.gov.br/tabela/202), [área de 2010 — SIDRA 1301](https://sidra.ibge.gov.br/tabela/1301), [SGB — cartografia de Pelotas](https://rigeo.sgb.gov.br/handle/doc/25531) e [serviço vetorial SGB](https://geoportal.sgb.gov.br/server/rest/services/gestaoterritorial/risco/MapServer/0).

Os arquivos brutos, URLs, horários de aquisição e hashes SHA-256 estão no [manifesto](data/raw/pelotas/manifest.json). A licença específica de reutilização de cada fonte ainda não foi auditada. O download do Atlas usa separador `;`, codificação Windows-1252 e decimais com ponto. A descrição da página de downloads e o manual têm referências de versões anteriores; para esta análise prevalecem o arquivo efetivamente adquirido e seu esquema.

## 2. O que os registros de Pelotas mostram

| Tipo registrado | Quantidade |
|---|---:|
| Estiagem e seca | 6 |
| Chuvas intensas | 6 |
| Enxurradas | 3 |
| Vendavais e ciclones | 2 |
| Inundações | 1 |

Há **10 registros ligados a chuvas/inundações/enxurradas**, mas apenas quatro entram no teste temporal de 2023–2025. Não há registro local desses tipos no intervalo de treinamento escolhido, de 2018 a novembro de 2022. Isso não prova ausência de eventos nesse período: o Atlas contém ocorrências registradas administrativamente.

Na auditoria local, não há protocolos repetidos, datas inválidas ou campos numéricos humanos nulos. Entretanto, **seis registros têm todos os campos humanos zerados**. Ausência de nulos não garante que os zeros sejam observações confiáveis. As fichas originais ainda precisam ser conferidas.

Para o protocolo `RS-F-4314407-13214-20240514`, com data do evento em 14/05/2024 e registro em 18/05/2024:

| Campo do Atlas | Valor declarado |
|---|---:|
| Desabrigados | 740 |
| Desalojados | 720 |
| Total de danos humanos diretos, campo derivado da fonte | 1.460 |
| Outros afetados | 104.000 |

Esses números são declarações do protocolo, não uma série diária de pessoas únicas. Não se somam automaticamente os campos para produzir um novo total. Na seca, há valores repetidos entre campos derivados e categorias; isso exige mapeamento específico por ameaça. Desabrigados também não equivalem à ocupação efetiva de abrigos. As definições das categorias constam no [manual oficial](https://atlasdigital.mdr.gov.br/arquivos/Atlas_Digital_Desastres_Manual_Aplicacao.pdf).

Os valores de “outros afetados” de setembro de 2023 e dezembro de 2025, respectivamente 327.623 e 327.772, são próximos da população municipal. Precisam de revisão semântica com os formulários originais; não foram descartados nem limitados artificialmente ao Censo 2022. Diferença entre datas de referência não caracteriza erro por si só.

### Há informação territorial no próprio Atlas

Sete registros contêm listas de códigos de setores censitários:

| Evento | Tipo | Setores distintos declarados |
|---|---|---:|
| 20/03/2020 | Estiagem e seca | 43 |
| 07/02/2022 | Estiagem e seca | 45 |
| 18/01/2023 | Estiagem e seca | 139 |
| 13/07/2023 | Vendaval/ciclone | 23 |
| 23/09/2023 | Chuvas intensas | 91 |
| 14/05/2024 | Chuvas intensas | 65 |
| 09/12/2025 | Chuvas intensas | 83 |

Os códigos extraídos têm 15 dígitos, prefixo de Pelotas e não se repetem dentro de cada registro. Foram exportados em [vínculos evento–setor](data/processed/pelotas/vinculos_evento_setor_declarados.csv), com população afetada local e versão da malha deixadas desconhecidas.

Essa é uma oportunidade concreta de evolução: identificar a malha compatível, cruzar os códigos com polígonos e confrontar a declaração com satélite e levantamentos locais. A presença do código não prova que todo o setor inundou; a ausência não é rótulo negativo. Não distribuir o total municipal de afetados por esses setores como se houvesse contagem observada em cada um. Os setores declarados após o desastre não podem entrar como preditores de uma previsão emitida antes dele.

## 3. Região e território

Pelotas pertence à região imediata `430009` e à intermediária `4302`. A região intermediária reúne 24 municípios e serve como ponto inicial de comparação. Para transferência científica, a semelhança hidrológica deve prevalecer sobre pertencer à mesma região administrativa: Rio Grande, São José do Norte e São Lourenço do Sul são candidatos a investigar, sem presumir que possuam a mesma resposta a chuva, vento e elevação lagunar.

O campo macrorregional `Sul` do Atlas é constante em um recorte somente do RS. Não distingue os municípios desse experimento. A região intermediária, por sua vez, permite testar diferenças espaciais. Dentro de Pelotas, esses identificadores também são constantes e não explicam variações entre bairros ou eventos.

### Setores de risco efetivamente obtidos

| Classificação SGB | Setores | Domicílios estimados | Pessoas estimadas |
|---|---:|---:|---:|
| Alto | 6 | 7.879 | 31.516 |
| Muito alto | 5 | 3.808 | 15.232 |
| Total | 11 | 11.687 | 46.748 |

As 11 geometrias são válidas e não apresentam sobreposição de área relevante entre si. A união tem aproximadamente **9,592 km²**, dos quais **9,582 km²** estão dentro do limite municipal adquirido. A pequena diferença entre limites deve ser preservada como questão cartográfica, sem alterar contagens de pessoas por proporção de área.

Em todos os setores, `num_pess = 4 × num_domi`. O padrão é consistente com uma estimativa por fator fixo; o método precisa ser confirmado no produto original. Somar esses campos não produz uma pesquisa de pessoas únicas nem uma contagem de atingidos em 2024. Os setores mapeados tampouco esgotam todas as áreas inundáveis do município.

O serviço traz datas entre 17/03/2025 e 26/04/2025; um setor tem data posterior ao intervalo de campo informado no resumo do relatório. Essa diferença fica registrada para conferência de versão.

![Territórios de risco de inundação em Pelotas, SGB 2025](reports/pelotas/territorio_pelotas.png)

Os [atributos dos setores](data/processed/pelotas/setores_risco_sgb_2025.csv) permitem priorização territorial descritiva. Esses polígonos foram mantidos fora do experimento histórico, pois são posteriores a 2024. Para estimar exposição a um novo cenário, será necessário cruzar a ameaça prevista com população espacializada; a simples pertença a um setor de risco não fornece probabilidade calibrada nem número futuro de afetados.

## 4. Experimento executado

**Pergunta testada:** informado um cenário de tipo de desastre e mês, região, população e área municipal ajudam a estimar os impactos humanos declarados? Trata-se de estimativa condicional retrospectiva. Não foi testado se o desastre acontecerá, em qual dia ocorrerá ou qual será sua mancha.

O recorte contém COBRADE `12100`, `12200`, `12300` e `13214`: inundações, enxurradas, alagamentos e chuvas intensas. A classificação administrativa “chuvas intensas” foi preservada; não foi convertida automaticamente em inundação lagunar.

- Treino: eventos de 2018 a novembro de 2022, com registro anterior a dezembro de 2022; 246 registros em 156 municípios, sem qualquer evento de Pelotas.
- Teste: 2023–2025, com 1.412 registros, sendo 1.408 fora de Pelotas e quatro em Pelotas. Há embargo de um mês entre o limite permitido de treino e o início de teste.
- Os episódios de 2023–2025 ficam inteiramente no período de teste. O teste regional permite municípios já vistos em outros anos; Pelotas tem exclusão espacial completa do treino.
- Alvos separados: `DH_DESABRIGADOS` e `DH_OUTROS AFETADOS`. Não são sinônimos de exposição ou de demanda logística.
- Preditores: tipo informado, mês, região intermediária e população, área e densidade de 2010. O Censo 2022 e os setores SGB 2025 não entram no treinamento.
- Um registro de Pinto Bandeira foi excluído por ausência de atributos municipais de 2010; não houve imputação de ausência como zero.

Foram comparadas mediana por tipo, taxas históricas média/mediana multiplicadas pela população municipal e quatro Random Forests: tipo+mês; adição de região; adição de território; e previsão da taxa de impacto multiplicada pela população. Cada floresta usa 200 árvores, profundidade máxima 8, mínimo de 10 registros por folha e semente 42. Não houve busca de hiperparâmetros no teste.

### Erro em Pelotas

MAE em pessoas nos quatro registros locais de teste, preservando os zeros declarados:

| Modelo | Desabrigados | Outros afetados |
|---|---:|---:|
| Mediana por tipo | 234,8 | 189.818,3 |
| Taxa mediana × população | 234,8 | 189.435,1 |
| Taxa média × população | 212,8 | 174.329,6 |
| RF tipo + mês | 231,2 | 188.506,0 |
| RF + região | 233,7 | 188.081,1 |
| RF + região + território | 232,4 | 188.914,4 |
| RF da taxa + região + território | 232,0 | 186.231,3 |

O ajuste por população melhora a referência em Pelotas, mas continua com erro elevado. As florestas testadas não superam a referência proporcional pela taxa média. A inclusão de território na floresta de contagens tampouco supera a floresta de tipo+mês em Pelotas. Quatro registros não sustentam conclusão estatística sobre superioridade entre modelos.

### Verificação do evento de maio de 2024

| Modelo/campo | Desabrigados | Outros afetados |
|---|---:|---:|
| Valor declarado no Atlas | 740 | 104.000 |
| Taxa média × população | 146,5 | 31.038,4 |
| RF + região + território | 4,8 | 1.885,3 |
| RF da taxa + região + território | 4,6 | 8.770,8 |

Essas são saídas retrospectivas para diagnóstico, não recomendações de dimensionamento. As subestimações são grandes. As árvores de contagens têm dificuldade de extrapolar a escala de municípios/eventos raros; prever taxas reduz esse problema de escala, mas não fornece a intensidade ambiental ausente.

### Resultado regional e sensibilidade

No teste fora de Pelotas, o MAE de desabrigados foi 84,1 na mediana por tipo e 86,9 na floresta com região e território. Para “outros afetados”, foi 9.315,4 e 9.043,5, respectivamente. A floresta só de tipo+mês teve erro menor nesse segundo alvo: 8.706,6. Portanto, não há evidência consistente de ganho ao acrescentar as variáveis territoriais utilizadas.

Uma repetição excluiu registros com todos os campos humanos zerados: restaram 179 registros de treino e 1.297 de teste, mantendo quatro em Pelotas. Na floresta de contagens com região e território, os MAEs locais foram 221,8 desabrigados e 187.238,1 outros afetados. A alteração não resolveu o erro elevado. Excluir esses registros muda a população avaliada e pode introduzir seleção por impacto; é uma análise de sensibilidade, não correção comprovada da base.

As [métricas completas](reports/pelotas/metricas.csv), [saídas locais por evento](reports/pelotas/predicoes_pelotas.csv) e [configuração do experimento](reports/pelotas/experimento.json) preservam todos os modelos e as duas políticas de zeros.

## 5. O que o teste permite concluir

| Produto pretendido | Situação após esta análise | Próxima condição para avanço |
|---|---|---|
| Histórico municipal por ameaça | Executável; auditoria inicial concluída | Conciliar protocolos com fichas e versões originais |
| Mapa de territórios e população em risco | Executável como descrição do SGB 2025 | Confirmar método populacional e atualizar cobertura |
| Exposição populacional a um cenário | Viável em princípio; cálculo por mancha ainda não executado | Malha censitária compatível, população setorial e mancha do cenário |
| Estimativa condicional de impactos municipais | Testada, com desempenho insuficiente para uso operacional | Intensidade do evento, exposição prevista e mais eventos comparáveis |
| Probabilidade futura de inundação por território | Não testada | Chuva/nível/vento com horários de emissão, DEM e rótulos espaço-temporais |
| Número futuro de pessoas afetadas por bairro/H3 | Não validado | Contagens locais observadas ou modelo de impacto agregado devidamente validado |
| Demanda de abrigos, resgates e suprimentos | Não testada | Histórico próprio de ocupação, permanência, capacidade e atendimento |

O caminho mais fundamentado continua sendo o proposto no motor: ameaça física → exposição → impacto. População municipal e região são contexto, mas não medem quanto do território realmente recebeu água, duração do evento, eficiência de diques e bombas ou mobilidade dos moradores. No experimento, também há forte mudança entre os eventos do período de treino e os grandes episódios de teste.

O snapshot do Atlas é de 2026 e pode conter revisões posteriores aos eventos. Filtrar `Data_Registro` ajuda, mas não prova que o valor consolidado já estivesse disponível naquela data. Portanto, mesmo com separação temporal, este resultado não é um backtest operacional com versões históricas preservadas.

## 6. Próximo experimento indicado para Pelotas

1. Confirmar a versão dos 65 setores declarados em maio de 2024 e obter a malha e os agregados censitários correspondentes. Não juntar códigos a uma malha de outro censo sem tabela de correspondência.
2. Obter mancha observada com data de aquisição e máscara de observação válida. Distinguir água permanente, área não observada e inundação; o teste atual não adquiriu nem validou essa mancha.
3. Cruzar população com a mancha para calcular exposição, preservando os totais do censo e explicitando a distribuição intrassetorial. Comparar com os impactos declarados sem igualar expostos a afetados.
4. Integrar chuva, vento e nível hídrico históricos, além de DEM, diques e drenagem. Compatibilizar a referência vertical antes de calcular profundidades. As séries ambientais não foram adquiridas nesta etapa.
5. Repetir em eventos anteriores e municípios comparáveis. Separar episódios climáticos completos e manter Pelotas como teste de transferência; medir erros também nos eventos extremos.
6. Para antecipação real, usar previsões arquivadas e dados disponíveis no instante de emissão. Comparar persistência/limiares, modelo de inundação conectada e modelo híbrido, com critérios de aceitação definidos antes da avaliação.

Até concluir esses passos, o MVP pode apresentar os territórios do SGB, histórico e cenários explicitamente condicionais. As saídas numéricas do modelo de impacto testado devem permanecer restritas ao diagnóstico experimental.

## 7. Reprodução e entregáveis

```bash
python -m pip install -r scripts/requirements-pelotas.txt
python scripts/pelotas_viabilidade.py
# Para adquirir fontes ausentes em outra instalação:
python scripts/pelotas_viabilidade.py --download
```

O [script](scripts/pelotas_viabilidade.py) verifica os hashes dos snapshots, valida junções e geometrias, extrai os vínculos declarados de setores, gera o mapa e executa os experimentos. Arquivos grandes ficam disponíveis localmente, fora do versionamento. Se uma fonte mudar, o hash divergente interrompe a execução; uma atualização exige novo snapshot e manifesto explícito.

Resultados adicionais: [auditoria](reports/pelotas/auditoria.json), [geometria e população em risco](reports/pelotas/territorio.json), [ambiente utilizado](reports/pelotas/ambiente.json), [eventos de Pelotas](data/processed/pelotas/eventos_pelotas.csv) e [dataset do experimento](data/processed/pelotas/dataset_impactos_rs.csv).
