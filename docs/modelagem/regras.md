# Regras de integridade, histórico e acesso

## 1. Princípios gerais

- IDs internos não dependem de documentos pessoais ou identificadores do chatbot. Número de protocolo é único e imutável; sua formatação será definida pela administração na implementação.
- FKs obrigatórias não aceitam referências inexistentes. Exclusão de registros referenciados é restrita; cadastros operacionais são desativados. Uma política futura de retenção poderá prever anonimização ou eliminação controlada, incluindo arquivos e cópias externas.
- Quantidades e capacidades não são negativas; campos quantitativos desconhecidos são nulos, nunca zero inventado. Intervalos fechados exigem fim >= início. Vínculos temporais usam intervalos [início, fim), com fim nulo indicando vigência.
- Geometrias devem ser válidas e usar SRID 4326. Precisão é expressa em metros e não negativa. Endereço sem coordenadas pode abrir atendimento; não deve aparecer como ponto exato no mapa.
- Registros importados não recebem confirmação técnica automática. Avaliações, irregularidades, prioridades e decisões sobre benefícios precisam de autoria e procedência.
- Restrições entre tabelas devem ser implementadas com FKs compostas, restrições ou transações/serviços de domínio conforme o caso. A ausência de uma FK simples suficiente não dispensa sua validação.

## 2. Estados e histórico

Os valores seguintes são a base da implementação. Catálogos podem ser ampliados por decisão administrativa; traduções de apresentação não mudam os códigos persistidos.

| Entidade/campo | Valores |
|---|---|
| Ocorrencia.classificacao | natural, individual |
| Ocorrencia.prioridade | nao_avaliada, baixa, media, alta, critica |
| EventoDesastre.situacao | monitoramento, ativo, encerrado |
| Ocorrencia.situacao | recebida, em_triagem, em_atendimento, concluida, cancelada |
| Protocolo.situacao | aberto, em_analise, em_execucao, suspenso, encerrado, cancelado |
| Encaminhamento.situacao | enviado, recebido, em_execucao, concluido, cancelado |
| TarefaAtendimento.situacao | pendente, em_execucao, concluida, cancelada |
| Vistoria.situacao | solicitada, agendada, realizada, cancelada |
| SolicitacaoLaudo.situacao | solicitada, em_analise, deferida, indeferida, atendida, cancelada |
| Entrega.situacao | planejada, realizada, cancelada |
| MovimentacaoEstoque.tipo | entrada, saida, transferencia, ajuste_entrada, ajuste_saida, devolucao |
| OperacaoAbrigo.situacao | aberta, encerrada |
| AlertaPublico.situacao | rascunho, publicado, retirado |
| RegistroImportado.situacao | recebido, processando, processado, revisao, erro |
| LoteImportacao.situacao | recebido, processando, concluido, concluido_com_pendencias |
| ConsultaCadUnico.resultado | pendente, localizado, nao_localizado, indisponivel, erro |
| Arquivo.situacao | recebido, disponivel, bloqueado, removido |
| VinculoImportacao.acao | criado, atualizado, vinculado |
| AreaGeografica.categoria | risco_enchente, risco_geologico, vento_previsto, area_atingida, outra |
| Dano.categoria | cobertura, estrutura, bens_domesticos, infraestrutura, outro |
| DocumentoEmitido.tipo | laudo, relatorio_vistoria, declaracao, outro |
| AlertaPublico.severidade | informativo, atencao, alerta, emergencia |

- Mudança de situação do protocolo grava o estado atual e uma linha de histórico na mesma transação. Abertura também produz histórico, sem estado anterior.
- Troca de responsável, prioridade, encaminhamento, capacidade operacional ou dados cadastrais relevantes gera auditoria. Reabertura de protocolo exige motivo e novo histórico; preserva o encerramento anterior no histórico e limpa o encerramento atual.
- Encerrar protocolo exige motivo e resolução ou cancelamento de suas tarefas e encaminhamentos abertos. Concluir ocorrência exige não haver protocolos abertos; reabertura de protocolo reabre também a ocorrência, de forma auditada.
- Datas de execução e resultados são exigidos ao concluir tarefas e encaminhamentos. Cancelamentos exigem justificativa, armazenada no resultado ou motivo próprio.
- Concluir vistoria exige equipe, data, conclusões e recomendações, ainda que estas indiquem ausência de medidas necessárias. Emitir documento exige arquivo disponível e emissor ativo autorizado.
- Documento, vistoria e solicitação vinculados devem pertencer ao mesmo protocolo e ao mesmo imóvel quando aplicável. Solicitação passa a atendida apenas após emissão de documento correspondente.
- Documentos emitidos não mudam de arquivo. Retificações mantêm número/tipo, incrementam versão e referenciam a versão substituída; não se permite ciclo ou duas sucessoras válidas da mesma versão.
- Expiração de alerta é calculada pela validade, sem apagar publicação. Publicar exige fonte, área, severidade, validade e publicador; correção de conteúdo publicado cria substituto. Retirada exige auditoria com motivo.

## 3. Famílias, locais e atendimento

- A mesma pessoa pode participar de vários atendimentos. Nome ou endereço coincidente não comprova identidade. CPF é opcional, normalizado sem pontuação; um conflito vai para revisão antes de qualquer criação/vinculação conflitante.
- Responsável familiar precisa ser membro vigente; encerrar seu vínculo exige substituir ou remover a responsabilidade na mesma operação. O histórico da troca fica na auditoria. O modelo não presume que famílias tenham composição imutável ou que uma pessoa nunca participe de outra unidade familiar.
- Alterar endereço não reescreve locais históricos: novo endereço cria Local e novo vínculo residencial. Corrigir erro de digitação é permitido com auditoria, sem alterar o significado territorial do registro.
- Se ocorrência indicar imóvel, o local deve ser o local desse imóvel. Outros imóveis afetados podem ser associados pelos danos; vistoria/solicitação só referencia imóvel da ocorrência ou de seus danos, ou registra primeiro esse vínculo.
- FamiliaOcorrencia preserva a quantidade declarada no atendimento. Se corrigida, manter valor anterior na auditoria. Não recalcular esse número com base na composição familiar atual.
- Dano com quantidade exige unidade. Um dano declarado só se torna verificado com avaliador e data. Verificação não apaga origem e descrição declarada, que permanecem no histórico auditado.
- Arquivos disponíveis têm tamanho e hash calculados, referência privada e tipo validado. Arquivo bloqueado não pode ser publicado ou usado para emitir documento. Vínculo com dano e ocorrência deve respeitar a mesma ocorrência.

## 4. Entregas e estoque

- Entrada exige depósito de destino; saída exige origem; transferência exige origem e destino diferentes; ajuste exige o depósito correspondente e motivo. Fornecedor é opcional em entradas, permitindo doações ou origem de outro órgão registrada no motivo.
- Movimentações contêm ao menos um item. Efetivação e itens são atômicos; não existe movimentação efetivada vazia. Transferência debita e credita na mesma transação.
- Uma entrega pertence à mesma ocorrência de seu protocolo e de FamiliaOcorrencia. Recebedor pode ser representante, sem obrigatoriedade de integrar a família; seu papel fica na PessoaOcorrencia.
- Realizar entrega exige data, responsável, recebedor, comprovante disponível e ao menos uma quantidade entregue positiva. Gravar saída e entrega na mesma transação. Itens/quantidades da saída devem corresponder exatamente às quantidades entregues positivas.
- A saída de entrega é exclusiva dessa entrega. Entrega planejada/cancelada não possui saída. Entrega realizada não é cancelada nem tem quantidades sobrescritas: devolução gera movimento separado.
- Complementação de entrega parcial cria outra entrega no mesmo protocolo e família. A diferença entre planejado e entregue não gera crédito nem reserva automática de estoque.
- Devolução informa destino e entrega original, sem origem de depósito; itens não podem exceder o total entregue menos devoluções anteriores. O recebedor registra o material fisicamente retornado, com responsável e motivo.
- Correções contábeis usam ajustes compensatórios referenciando o movimento original. Não se apagam movimentos; compensações ligadas à entrega também precisam preservar a coerência entre distribuição e estoque.
- Quantidade de material não fracionável deve ser inteira. Bloquear saída, transferência ou ajuste que resulte em saldo negativo, verificando saldo sob controle de concorrência na mesma transação.
- Alterar unidade do material após uso é proibido; cadastrar outro material para outra unidade. Depósitos inativos não recebem novas operações, salvo correção autorizada e auditada.

## 5. Abrigos e dados públicos

- Não abrir operações simultâneas no mesmo abrigo. Capacidade operacional pode diferir da cadastrada, mediante registro auditado da decisão.
- Acolhimento exige ao menos uma PessoaAcolhida. Todos os integrantes devem ter vínculo com a família na entrada, permitindo cadastrar pessoa sem CPF durante acolhimento. Pessoas sem família identificada recebem cadastro familiar provisório.
- Entradas/saídas individuais devem estar contidas no intervalo familiar e na operação. Não encerrar acolhimento com pessoas presentes nem operação com acolhimentos abertos.
- Ocupação é a contagem de pessoas presentes por instante, nunca quantidade de famílias. Não permitir presença simultânea da mesma pessoa em dois abrigos.
- Capacidade não impede registrar uma pessoa já acolhida fisicamente: excedente gera sinalização operacional e auditoria com motivo. A interface futura deve mostrar capacidade, ocupação e excedente.
- Áreas e previsões mantêm versões e fontes. Revisões não alteram geometrias históricas vinculadas a eventos. Observações representam medições; previsões representam estimativas, sempre identificadas como tal.
- Consulta pública permite somente alertas publicados e válidos, áreas publicáveis, localização de abrigos e dados operacionais agregados aprovados. Não expõe locais residenciais, CPF, contatos, imagens de danos ou vulnerabilidades. Previsões vencidas permanecem disponíveis apenas como histórico identificado.

## 6. Importação e CadÚnico

1. Identificar sistema, lote e objeto externo. Usar tipo e chave externa para resolver RegistroExterno; mensagens de transporte não devem ser confundidas com identificadores de ocorrência.
2. Identificar versão pelo contrato de origem. Se a origem não a fornecer, usar hash canônico do conteúdo como versao_origem; um conteúdo idêntico é a mesma versão. Conteúdo diferente com a mesma versão explícita é conflito, sem sobrescrita silenciosa.
3. Registrar payload privado e processamento. Reenvio da mesma versão retorna o resultado existente; nova versão cria RegistroImportado. Repetição por erro retenta o registro existente, incrementando tentativas e auditando o resultado.
4. Validar e resolver referências externas. Em ambiguidade, marcar revisão e não unir cadastros automaticamente. Aplicação de cada registro é transacional: vínculos e mudanças locais são confirmados juntos.
5. Criar VinculoImportacao para cada entidade criada, atualizada ou reconhecida. A origem inicial permanece no cadastro; atualizações posteriores ficam rastreáveis nos vínculos e auditoria.
6. Finalizar o lote somente depois do processamento de seus registros. Lotes com erros/revisões ficam concluídos com pendências; o reprocessamento pode concluir o lote depois. Reenvio em outro lote não duplica a versão original; o lote repetido registra o recebimento na auditoria.

Importações não substituem automaticamente avaliações técnicas ou dados verificados por informações declaradas. Conflitos de endereço, composição familiar ou CPF seguem para revisão, preservando o conteúdo recebido. Operações concorrentes são protegidas pelas unicidades e por transações.

ConsultaCadUnico registra alvo, fonte, horários e resultado, inclusive falha e ausência de registro. Uma consulta com resultado localizado exige referência privada da resposta; indisponibilidade não equivale a não localização. Nenhum resultado concede ou nega benefício automaticamente. Somente atributos previstos no contrato autorizado serão incorporados, com rastreabilidade e revisão de divergências.

## 7. Acesso e auditoria

- Perfis concedem ações por recurso; a aplicação também filtra o âmbito de dados por órgão/equipe responsável ou encaminhamento recebido. Acesso transversal requer permissão explícita. Acesso negado é o padrão.
- Referência inicial de perfis: administrador de acesso, coordenação, atendimento, equipe técnica e logística. O primeiro gerencia usuários/perfis; não recebe acesso pessoal irrestrito automaticamente. Coordenação acompanha processos; atendimento cadastra relatos; técnicos registram vistorias/documentos; logística movimenta estoque e entregas com dados pessoais mínimos.
- CPF, contato, vulnerabilidade, resposta cadastral e anexos privados exigem permissão específica. Perfil público não corresponde a UsuarioInterno: consulta uma projeção autorizada, sem acesso direto às tabelas.
- Auditoria registra ator humano ou sistema, instante, ação, alvo, correlação e motivo quando exigido. A referência genérica de alvo é intencional para atender múltiplas entidades; o serviço de auditoria valida sua existência no momento da ação.
- Não copiar CPF, tokens, payloads brutos, imagens ou respostas cadastrais para logs gerais. Histórico cadastral que necessite valores anteriores fica em HistoricoDado, com acesso restrito e retenção própria; `campos_alterados` indica os nomes. Alteração e histórico são gravados na mesma transação. Consultas desse histórico também são auditadas.
- Armazenamento de arquivos e payloads exige acesso autenticado, criptografia e referências temporárias quando expostos à aplicação. Remoção por política de retenção preserva apenas metadados permitidos e marca arquivo removido.
- Essas regras são requisitos técnicos do modelo; política de retenção e autorização de integração precisam de definição institucional antes da produção.
