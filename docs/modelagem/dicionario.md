# Dicionário de dados

## Convenções

Modelo lógico: os tipos abaixo não constituem DDL. `ID` representa identificador interno UUID; `texto`, `inteiro`, `decimal`, `booleano`, `data`, `instante` e `geometria` indicam tipos conceituais. Instantes têm fuso horário. Quantidades usam decimal exato, nunca ponto flutuante.

Todas as entidades têm `id: ID` como PK e `criado_em: instante`, obrigatórios, inclusive tabelas associativas. `?` indica campo opcional; os demais são obrigatórios. Campos terminados em `_id` são FKs para a entidade correspondente, salvo `ator_externo_id`, que é um identificador textual externo. As exceções de nomes estão explicitadas. Cada referência de FK aceita um único registro; a cardinalidade inversa é muitos, exceto quando houver unicidade indicada.

Entidades mutáveis também têm `atualizado_em: instante`. Registros históricos não são sobrescritos: correções geram novos registros ou eventos de auditoria. O catálogo de estados e as exigências condicionais estão nas [regras](regras.md).

`situacao`, `classificacao`, `papel`, `categoria`, `resultado`, `tipo` e `prioridade`, quando usados como discriminadores, são domínios controlados, não texto livre. Descrições e observações são texto livre. Um atributo chamado `ativo` é booleano. Contatos são tratados como texto, preservando prefixos e zeros.

## 1. Eventos e atendimento

| Entidade | Atributos além dos comuns | Restrições e referências |
|---|---|---|
| TipoOcorrencia | codigo: texto; nome: texto; descricao?: texto; ativo | codigo único; classificação não é fixada pelo tipo |
| EventoDesastre | nome: texto; descricao?: texto; inicio: instante; fim?: instante; situacao | fim >= inicio |
| EventoTipo | evento_id; tipo_ocorrencia_id | evento_id → EventoDesastre; par único |
| Ocorrencia | classificacao; tipo_ocorrencia_id; evento_id?; local_id; imovel_id?; ocorrido_em?: instante; recebido_em: instante; descricao: texto; prioridade; situacao; motivo_prioridade?: texto; registro_origem_id? | evento_id → EventoDesastre; registro_origem_id → RegistroImportado; classificação natural/individual |
| Protocolo | numero: texto; ocorrencia_id; finalidade: texto; aberto_em: instante; encerrado_em?: instante; responsavel_id?; situacao; motivo_encerramento?: texto | numero único; responsavel_id → UsuarioInterno |
| HistoricoProtocolo | protocolo_id; situacao_anterior?: texto; situacao_nova: texto; ocorrido_em: instante; autor_id?; origem: texto; observacao?: texto | autor_id → UsuarioInterno; imutável; origem identifica ação humana/sistema |
| Encaminhamento | protocolo_id; orgao_id; responsavel_id?; motivo: texto; enviado_em: instante; prazo?: instante; concluido_em?: instante; situacao; resultado?: texto | orgao_id é destino; responsavel_id → UsuarioInterno |
| TarefaAtendimento | protocolo_id; encaminhamento_id?; etapa_procedimento_id?; equipe_id?; responsavel_id?; descricao: texto; prazo?: instante; iniciada_em?: instante; concluida_em?: instante; situacao; resultado?: texto | responsavel_id → UsuarioInterno; encaminhamento e tarefa pertencem ao mesmo protocolo |
| ProcedimentoOperacional | codigo: texto; versao: inteiro; titulo: texto; descricao: texto; vigente_desde: instante; vigente_ate?: instante | (codigo, versao) único; versão publicada imutável |
| EtapaProcedimento | procedimento_id; ordem: inteiro; descricao: texto; orgao_sugerido_id? | procedimento_id → ProcedimentoOperacional; orgao_sugerido_id → Orgao; (procedimento_id, ordem) único |

Uma ocorrência pode ser cadastrada antes da abertura de protocolo. O cadastro da ocorrência não implica confirmação de dano, irregularidade habitacional ou elegibilidade para benefício.

## 2. Pessoas, famílias e território residencial

| Entidade | Atributos além dos comuns | Restrições e referências |
|---|---|---|
| Pessoa | nome: texto; cpf?: texto; nascimento?: data; telefone?: texto; email?: texto; registro_origem_id? | CPF normalizado, único quando presente; registro_origem_id → RegistroImportado |
| Familia | responsavel_id?; cadastrada_em: instante; observacao?: texto; registro_origem_id? | responsavel_id → Pessoa; registro_origem_id → RegistroImportado |
| MembroFamilia | familia_id; pessoa_id; parentesco: texto; inicio: data; fim?: data | histórico temporal; mesmo vínculo não pode ter períodos sobrepostos |
| CondicaoVulnerabilidade | codigo: texto; nome: texto; descricao?: texto; ativo | codigo único; não armazenar diagnóstico desnecessário |
| PessoaVulnerabilidade | pessoa_id; condicao_id; inicio: data; fim?: data; natureza: texto; origem: texto; verificado_em?: instante; verificador_id? | condicao_id → CondicaoVulnerabilidade; verificador_id → UsuarioInterno; natureza declarada/verificada |
| Local | logradouro?: texto; numero?: texto; complemento?: texto; bairro?: texto; municipio: texto; uf: texto; cep?: texto; referencia?: texto; ponto?: geometria; precisao_m?: decimal; origem: texto | ponto é Point; endereço parcial permitido; requer ponto ou descrição suficiente de localização |
| Imovel | local_id; tipo: texto; descricao?: texto; referencia_cadastral?: texto | múltiplos imóveis podem compartilhar um local |
| ResidenciaFamilia | familia_id; imovel_id; inicio: data; fim?: data; natureza: texto; origem: texto | natureza declarada/verificada; não impõe residência única por família |
| FamiliaOcorrencia | familia_id; ocorrencia_id; moradores_declarados?: inteiro; necessidades?: texto; registrado_em: instante; origem: texto | (familia_id, ocorrencia_id) único; quantidade desconhecida é nula |
| PessoaOcorrencia | pessoa_id; ocorrencia_id; papel: texto; registrado_em: instante; origem: texto | (pessoa_id, ocorrencia_id, papel) único; papéis solicitante, afetada, contato, testemunha |

O responsável familiar é opcional durante importação incompleta; quando informado, deve ser membro vigente. CPF, nascimento e contatos não são obrigatórios para acolher um relato. O modelo não armazena marca fixa de “idoso”: a idade é calculada na data do atendimento quando houver nascimento conhecido. Vulnerabilidades declaradas permanecem distinguíveis das verificadas.

## 3. Danos e documentos

| Entidade | Atributos além dos comuns | Restrições e referências |
|---|---|---|
| Dano | ocorrencia_id; imovel_id?; categoria; descricao: texto; quantidade?: decimal; unidade?: texto; natureza: texto; avaliado_em?: instante; avaliador_id?; avaliacao?: texto | avaliador_id → UsuarioInterno; natureza declarado/verificado |
| Arquivo | chave_armazenamento: texto; nome_original: texto; mime_type: texto; tamanho_bytes: inteiro; hash_conteudo: texto; recebido_em: instante; capturado_em?: instante; origem: texto; situacao; registro_origem_id? | chave única; hash não precisa ser único; registro_origem_id → RegistroImportado |
| OcorrenciaArquivo | ocorrencia_id; arquivo_id; legenda?: texto | par único |
| DanoArquivo | dano_id; arquivo_id; legenda?: texto | par único |
| Vistoria | protocolo_id; imovel_id; equipe_id?; agendada_em?: instante; realizada_em?: instante; situacao; conclusoes?: texto; recomendacoes?: texto | equipe obrigatória para concluir; protocolo e imóvel compatíveis com ocorrência |
| VistoriaArquivo | vistoria_id; arquivo_id; legenda?: texto | par único |
| SolicitacaoLaudo | protocolo_id; solicitante_id; imovel_id; finalidade: texto; solicitada_em: instante; situacao; justificativa_decisao?: texto | solicitante_id → Pessoa |
| DocumentoEmitido | protocolo_id; vistoria_id?; solicitacao_laudo_id?; tipo; numero: texto; versao: inteiro; emitido_em: instante; emissor_id; arquivo_id; substitui_id? | emissor_id → UsuarioInterno; substitui_id → DocumentoEmitido; (tipo, numero, versao) único; arquivo_id único |

Documento emitido é imutável. Retificação cria nova versão, referenciando a anterior; sua invalidação é auditada. Arquivos de integração podem aguardar vinculação durante processamento, mas não são acessíveis publicamente.

## 4. Órgãos e recursos

| Entidade | Atributos além dos comuns | Restrições e referências |
|---|---|---|
| Orgao | nome: texto; sigla?: texto; tipo: texto; contato?: texto; ativo | inclui secretarias e órgãos parceiros |
| UsuarioInterno | orgao_id; pessoa_id?; identificador_autenticacao: texto; nome_exibicao: texto; ativo | identificador de autenticação único; não guarda senha em texto |
| Equipe | orgao_id; nome: texto; descricao?: texto; ativo | órgão coordenador único |
| MembroEquipe | equipe_id; usuario_id; inicio: instante; fim?: instante; funcao: texto | usuario_id → UsuarioInterno; vínculo temporal sem sobreposição do mesmo par |
| Fornecedor | nome: texto; documento?: texto; contato?: texto; ativo | documento normalizado único quando presente |
| Material | codigo: texto; nome: texto; descricao?: texto; unidade: texto; fracionavel: booleano; ativo | codigo único; unidade não muda após movimentações |
| Deposito | nome: texto; local_id; orgao_id; ativo | órgão responsável |
| MovimentacaoEstoque | tipo; origem_deposito_id?; destino_deposito_id?; fornecedor_id?; responsavel_id; efetivada_em: instante; motivo: texto; entrega_devolucao_id?; compensa_id? | origem/destino → Deposito; responsavel_id → UsuarioInterno; entrega_devolucao_id → Entrega; compensa_id → MovimentacaoEstoque; imutável |
| ItemMovimentacao | movimentacao_id; material_id; quantidade: decimal | movimentacao_id → MovimentacaoEstoque; par único; quantidade > 0 |
| Entrega | protocolo_id; familia_ocorrencia_id; situacao; prevista_em?: instante; realizada_em?: instante; responsavel_id?; recebedor_id?; comprovante_id?; movimentacao_saida_id?; motivo_cancelamento?: texto | responsavel_id → UsuarioInterno; recebedor_id → Pessoa; comprovante_id → Arquivo; movimentacao_saida_id → MovimentacaoEstoque, único |
| ItemEntrega | entrega_id; material_id; quantidade_planejada: decimal; quantidade_entregue: decimal | par único; planejada > 0; 0 <= entregue <= planejada |

A entrega representa uma execução de distribuição, não uma autorização aberta indefinidamente. Uma entrega parcial é concluída com suas quantidades reais; a complementação será outra entrega. Não há tabela de saldo autoritativo: saldo é a soma algébrica das movimentações por depósito/material.

## 5. Mapas, abrigos e ambiente

| Entidade | Atributos além dos comuns | Restrições e referências |
|---|---|---|
| FonteDados | nome: texto; organizacao?: texto; referencia?: texto; descricao?: texto; ativo | identifica procedência, não credenciais |
| AreaGeografica | nome: texto; categoria; geometria: geometria; fonte_id; emitida_em: instante; valida_desde: instante; valida_ate?: instante; substitui_id?; publicavel: booleano | fonte_id → FonteDados; substitui_id → AreaGeografica; Point, LineString ou MultiPolygon; revisões imutáveis |
| EventoArea | evento_id; area_id; natureza: texto | evento_id → EventoDesastre; area_id → AreaGeografica; (evento_id, area_id, natureza) único; natureza prevista/atingida |
| Abrigo | nome: texto; local_id; orgao_id; capacidade_cadastrada: inteiro; contato_publico?: texto; ativo | capacidade >= 0 |
| OperacaoAbrigo | abrigo_id; evento_id?; inicio: instante; fim?: instante; capacidade_operacional: inteiro; situacao | evento_id → EventoDesastre; capacidade >= 0; uma operação aberta por abrigo |
| Acolhimento | operacao_abrigo_id; familia_id; entrada_em: instante; saida_em?: instante; observacao?: texto | envelope do acolhimento familiar |
| PessoaAcolhida | acolhimento_id; pessoa_id; entrada_em: instante; saida_em?: instante | períodos dentro do acolhimento e sem sobreposição para a mesma pessoa em qualquer abrigo |
| ObservacaoAmbiental | fonte_id; variavel: texto; valor: decimal; unidade: texto; localizacao: geometria; observado_em: instante; recebido_em: instante; referencia_externa?: texto | fonte_id → FonteDados; Point ou MultiPolygon; variável e unidade compatíveis |
| PrevisaoAmbiental | fonte_id; variavel: texto; valor: decimal; unidade: texto; localizacao: geometria; emitida_em: instante; valida_desde: instante; valida_ate: instante; referencia_externa?: texto | fonte_id → FonteDados; Point, LineString ou MultiPolygon; nova emissão não sobrescreve anterior |
| AlertaPublico | fonte_id; titulo: texto; mensagem: texto; severidade; situacao; emitido_em: instante; valido_desde: instante; valido_ate: instante; publicado_em?: instante; publicador_id?; substitui_id? | fonte_id → FonteDados; publicador_id → UsuarioInterno; substitui_id → AlertaPublico |
| AlertaArea | alerta_id; area_id | alerta_id → AlertaPublico; area_id → AreaGeografica; par único |
| AlertaEvento | alerta_id; evento_id | alerta_id → AlertaPublico; evento_id → EventoDesastre; par único |

Geometria de previsão representa a abrangência informada pela fonte, sem prometer precisão residencial. Alertas precisam de ao menos uma área para publicação; evento é opcional. O mapa público usa apenas áreas aprovadas para publicação e informações operacionais dos abrigos.

## 6. Importações, consultas e acesso

| Entidade | Atributos além dos comuns | Restrições e referências |
|---|---|---|
| SistemaOrigem | codigo: texto; nome: texto; descricao?: texto; ativo | codigo único; exemplos: chatbot e integração cadastral autorizada |
| LoteImportacao | sistema_origem_id; chave_lote: texto; recebido_em: instante; concluido_em?: instante; situacao; erro_resumido?: texto | (sistema_origem_id, chave_lote) único |
| RegistroExterno | sistema_origem_id; tipo_objeto: texto; chave_externa: texto | (sistema_origem_id, tipo_objeto, chave_externa) único |
| RegistroImportado | registro_externo_id; lote_id; versao_origem: texto; hash_conteudo: texto; referencia_payload: texto; recebido_em: instante; processado_em?: instante; situacao; tentativas: inteiro; erro_resumido?: texto | lote_id → LoteImportacao; (registro_externo_id, versao_origem) único; origem do lote deve coincidir com a do registro externo |
| VinculoImportacao | registro_importado_id; pessoa_id?; familia_id?; ocorrencia_id?; arquivo_id?; acao: texto; aplicado_em: instante | exatamente um destino preenchido por linha; acao criado/atualizado/vinculado; destino e registro únicos |
| ConsultaCadUnico | sistema_origem_id; pessoa_id?; familia_id?; solicitada_em: instante; respondida_em?: instante; solicitante_id?; referencia_externa?: texto; resultado; referencia_resposta?: texto; resumo?: texto | exatamente um alvo pessoa/família; solicitante_id → UsuarioInterno; histórico imutável após resposta |
| PerfilAcesso | codigo: texto; nome: texto; descricao?: texto; ativo | codigo único |
| Permissao | codigo: texto; descricao: texto | codigo único; ação e recurso, como `ocorrencia.ler` |
| UsuarioPerfil | usuario_id; perfil_id | usuario_id → UsuarioInterno; perfil_id → PerfilAcesso; par único |
| PerfilPermissao | perfil_id; permissao_id | perfil_id → PerfilAcesso; par único |
| Auditoria | usuario_id?; sistema_origem_id?; ator_externo_id?: texto; acao: texto; entidade: texto; registro_id: ID; ocorrido_em: instante; motivo?: texto; campos_alterados?: texto; correlacao?: texto | usuario_id → UsuarioInterno; registro_id é identificador auditado, sem FK polimórfica; autor humano ou sistema identificável |
| HistoricoDado | auditoria_id; campo: texto; valor_anterior?: texto; valor_novo?: texto | área restrita de histórico; ao menos um valor presente; valores estruturados serializados quando necessário; não inclui credenciais ou conteúdo binário |

O payload bruto e a resposta cadastral são referências privadas, não campos para exibição. O resumo de consulta não substitui dados estruturados de pessoa/família nem autoriza sobrescrita automática. A ausência de contrato real impede definir atributos específicos retornados pelo CadÚnico nesta etapa.

## Índices lógicos previstos

Além de PKs e unicidades, prever índices para FKs, protocolo por situação/responsável/data, ocorrência por evento/tipo/data, entrega por protocolo/família, movimentação por depósito/data, importação por situação e registros externos, e acolhimentos abertos. Geometrias de locais, áreas, observações e previsões precisam de índice espacial. A escolha final de índices compostos depende das consultas da aplicação e será validada na implementação física.
