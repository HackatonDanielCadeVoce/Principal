# Cenários de validação da modelagem

Esta matriz revisa a capacidade do modelo e orienta testes de integração quando houver implementação física. Não são testes executáveis de um banco existente.

| ID | Cenário e dados de exemplo | Resultado esperado |
|---|---|---|
| V01 | Enchente com duas áreas atingidas, três famílias e quatro ocorrências | Um EventoDesastre, vínculos EventoArea, quatro ocorrências e associações familiares independentes; nenhuma duplicação de evento por atendimento |
| V02 | Residência com risco de desabamento, solicitante sem CPF | Ocorrência individual sem evento; Pessoa, Imovel, Protocolo, Encaminhamento, Vistoria e SolicitacaoLaudo registráveis; documento depende de decisão e emissão |
| V03 | Tempestade provoca queda de árvore junto a uma residência | Tipo queda de árvore e classificação conforme a situação atendida; evento opcional; tipo não força classificação |
| V04 | Família muda de endereço entre dois atendimentos e perde um integrante de sua composição | Encerramento dos vínculos antigos e abertura dos novos; locais, composição histórica e moradores declarados no primeiro atendimento preservados |
| V05 | Relato informa cinco moradores, mas identifica apenas dois | FamiliaOcorrencia registra cinco; apenas dois MembroFamilia são conhecidos; não criar pessoas fictícias nem recalcular quantidade |
| V06 | Chatbot reenvia a mesma versão e as mesmas fotos | Mesmos RegistroExterno e RegistroImportado; nenhuma ocorrência ou vínculo de arquivo duplicado; resultado anterior reutilizado |
| V07 | Nova versão de relato altera endereço e contradiz um dado verificado | Nova versão preservada; revisão solicitada; dado verificado não é substituído automaticamente |
| V08 | Duas importações tentam cadastrar o mesmo CPF simultaneamente | Unicidade impede duas pessoas com o CPF; conflito é resolvido por vínculo confirmado ou revisão, sem perda do relato |
| V09 | Mensagem de atualização não possui identificador estável de ocorrência | Não usar o ID da mensagem para inventar correspondência com atendimento anterior; registrar e encaminhar ambiguidade para revisão |
| V10 | Entrega planejada de dez telhas realiza seis; outra entrega fornece quatro | Primeira entrega tem planejada 10/entregue 6; segunda 4/4; duas saídas totalizam dez; comprovantes e responsáveis independentes |
| V11 | Família devolve duas das dez telhas e depois tenta devolver outras nove | Devolução de duas aceita; nove rejeitada por exceder oito restantes; saldo reflete apenas retorno efetivo |
| V12 | Duas saídas concorrentes de sete unidades, com saldo inicial dez | Apenas uma pode efetivar; a outra falha por saldo insuficiente; saldo nunca fica negativo |
| V13 | Transferência de três unidades entre depósitos é interrompida | Débito e crédito confirmam juntos ou nenhum confirma; não existe perda intermediária de estoque |
| V14 | Entrega referencia protocolo de outra ocorrência | Rejeição por incompatibilidade com FamiliaOcorrencia, mesmo que todas as FKs existam |
| V15 | Família entra no abrigo com dois integrantes; terceiro chega no dia seguinte | Acolhimento familiar único e entradas individuais distintas; ocupação por instante reflete duas e depois três pessoas |
| V16 | Mesma pessoa é registrada simultaneamente em dois abrigos | Sobreposição rejeitada; transferência exige saída anterior e nova entrada |
| V17 | Abrigo excede capacidade operacional e tenta encerrar com pessoa presente | Presença real pode ser registrada com motivo e sinalização de excedente; encerramento é bloqueado enquanto houver acolhimento aberto |
| V18 | Previsão e alerta expiram; fonte publica nova delimitação | Histórico anterior permanece; nova geometria não altera EventoArea antigo; alerta vencido sai da consulta pública atual |
| V19 | Visitante consulta mapa e tenta abrir foto de uma família | Recebe apenas dados públicos autorizados; arquivo privado, localização residencial, CPF e vulnerabilidade não são expostos |
| V20 | Consulta ao CadÚnico falha, não localiza e depois localiza a família | Três consultas distinguíveis, com horários e resultados; falha não significa ausência de cadastro; dados declarados permanecem |
| V21 | Laudo é retificado após emissão | Nova versão/arquivo e relação substitui_id; original preservado; solicitante e imóvel continuam vinculados ao mesmo processo |
| V22 | Operador altera responsável do protocolo e quantidade declarada de moradores | Auditoria registra autor e motivo; HistoricoDado preserva os valores cadastrais anteriores necessários; histórico restrito |
| V23 | Tarefa aberta impede encerramento de protocolo | Encerramento rejeitado até resolução/cancelamento; histórico e estado atual sempre concordam |
| V24 | Usuário de logística tenta consultar resposta bruta de integração cadastral | Negado sem permissão específica; disponibilidade de função operacional não concede acesso cadastral amplo |
| V25 | Tentativa de excluir família com ocorrências e entregas | Exclusão direta rejeitada; eventual anonimização segue processo próprio de retenção, sem romper referências |

## Critérios de aceite desta entrega

- Cada entidade dos diagramas está definida no dicionário, com PK, FKs e obrigatoriedade.
- Todas as tabelas associativas definem unicidade ou regra temporal para evitar duplicação acidental.
- Informações declaradas e verificadas têm procedência distinguível; mudanças relevantes preservam histórico.
- Há caminho de rastreabilidade entre relato externo, atendimento, processo, documento e entrega.
- Há definição explícita para ausência de CPF, localização incompleta, reenvios, entrega parcial, devolução e falha de integração.
- Diagramas e documentos não pressupõem implementação de previsão própria ou acesso garantido ao CadÚnico.

## Verificação futura do banco

Na implementação física, converter V06–V08, V11–V14, V16, V21 e V23 em testes transacionais com um PostgreSQL/PostGIS real, incluindo sessões concorrentes nos casos indicados. Testar V19/V24 na camada de autorização e V18 nas consultas temporais. Validar índices com consultas representativas; não substituir testes de integridade por simples conferência do diagrama.
