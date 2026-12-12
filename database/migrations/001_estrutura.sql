-- PostgreSQL 18 + PostGIS. Apply using database/manage.py migrate.
CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA public;
CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public;
CREATE SCHEMA dc;
CREATE SCHEMA publico;
REVOKE ALL ON SCHEMA dc, publico FROM PUBLIC;
CREATE TABLE dc.tipo_ocorrencia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    nome text NOT NULL,
    descricao text,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (codigo),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.evento_desastre (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    descricao text,
    inicio timestamptz NOT NULL,
    fim timestamptz,
    situacao text NOT NULL DEFAULT 'monitoramento',
    CHECK (length(btrim(nome)) > 0),
    CHECK (situacao IN ('monitoramento','ativo','encerrado')),
    CHECK (length(btrim(situacao)) > 0),
    CHECK (fim IS NULL OR fim >= inicio)
);

CREATE TABLE dc.evento_tipo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    evento_id uuid NOT NULL,
    tipo_ocorrencia_id uuid NOT NULL,
    UNIQUE (evento_id,tipo_ocorrencia_id)
);

CREATE TABLE dc.ocorrencia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    classificacao text NOT NULL,
    tipo_ocorrencia_id uuid NOT NULL,
    evento_id uuid,
    local_id uuid NOT NULL,
    imovel_id uuid,
    ocorrido_em timestamptz,
    recebido_em timestamptz NOT NULL,
    descricao text NOT NULL,
    prioridade text NOT NULL DEFAULT 'nao_avaliada',
    situacao text NOT NULL DEFAULT 'recebida',
    motivo_prioridade text,
    registro_origem_id uuid,
    CHECK (classificacao IN ('natural','individual')),
    CHECK (length(btrim(classificacao)) > 0),
    CHECK (length(btrim(descricao)) > 0),
    CHECK (prioridade IN ('nao_avaliada','baixa','media','alta','critica')),
    CHECK (length(btrim(prioridade)) > 0),
    CHECK (situacao IN ('recebida','em_triagem','em_atendimento','concluida','cancelada')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.protocolo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    numero text NOT NULL,
    ocorrencia_id uuid NOT NULL,
    finalidade text NOT NULL,
    aberto_em timestamptz NOT NULL,
    encerrado_em timestamptz,
    responsavel_id uuid,
    situacao text NOT NULL DEFAULT 'aberto',
    motivo_encerramento text,
    UNIQUE (numero),
    CHECK ((situacao IN ('encerrado','cancelado')) = (encerrado_em IS NOT NULL)),
    CHECK (situacao NOT IN ('encerrado','cancelado') OR NULLIF(btrim(motivo_encerramento),'') IS NOT NULL),
    CHECK (length(btrim(numero)) > 0),
    CHECK (length(btrim(finalidade)) > 0),
    CHECK (situacao IN ('aberto','em_analise','em_execucao','suspenso','encerrado','cancelado')),
    CHECK (length(btrim(situacao)) > 0),
    CHECK (encerrado_em IS NULL OR encerrado_em >= aberto_em)
);

CREATE TABLE dc.historico_protocolo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    situacao_anterior text,
    situacao_nova text NOT NULL,
    ocorrido_em timestamptz NOT NULL,
    autor_id uuid,
    origem text NOT NULL,
    observacao text,
    CHECK (situacao_nova IN ('aberto','em_analise','em_execucao','suspenso','encerrado','cancelado')),
    CHECK (length(btrim(situacao_nova)) > 0),
    CHECK (length(btrim(origem)) > 0)
);

CREATE TABLE dc.encaminhamento (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    orgao_id uuid NOT NULL,
    responsavel_id uuid,
    motivo text NOT NULL,
    enviado_em timestamptz NOT NULL,
    prazo timestamptz,
    concluido_em timestamptz,
    situacao text NOT NULL DEFAULT 'enviado',
    resultado text,
    CHECK (situacao <> 'concluido' OR (concluido_em IS NOT NULL AND resultado IS NOT NULL)),
    CHECK (situacao <> 'cancelado' OR resultado IS NOT NULL),
    CHECK (length(btrim(motivo)) > 0),
    CHECK (situacao IN ('enviado','recebido','em_execucao','concluido','cancelado')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.tarefa_atendimento (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    encaminhamento_id uuid,
    etapa_procedimento_id uuid,
    equipe_id uuid,
    responsavel_id uuid,
    descricao text NOT NULL,
    prazo timestamptz,
    iniciada_em timestamptz,
    concluida_em timestamptz,
    situacao text NOT NULL DEFAULT 'pendente',
    resultado text,
    CHECK (situacao <> 'concluida' OR (concluida_em IS NOT NULL AND resultado IS NOT NULL)),
    CHECK (situacao <> 'cancelada' OR resultado IS NOT NULL),
    CHECK (length(btrim(descricao)) > 0),
    CHECK (situacao IN ('pendente','em_execucao','concluida','cancelada')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.procedimento_operacional (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    versao integer NOT NULL,
    titulo text NOT NULL,
    descricao text NOT NULL,
    vigente_desde timestamptz NOT NULL,
    vigente_ate timestamptz,
    UNIQUE (codigo,versao),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (versao > 0),
    CHECK (length(btrim(titulo)) > 0),
    CHECK (length(btrim(descricao)) > 0),
    CHECK (vigente_ate IS NULL OR vigente_ate >= vigente_desde)
);

CREATE TABLE dc.etapa_procedimento (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    procedimento_id uuid NOT NULL,
    ordem integer NOT NULL,
    descricao text NOT NULL,
    orgao_sugerido_id uuid,
    UNIQUE (procedimento_id,ordem),
    CHECK (ordem > 0),
    CHECK (length(btrim(descricao)) > 0)
);

CREATE TABLE dc.pessoa (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    cpf text,
    nascimento date,
    telefone text,
    email text,
    registro_origem_id uuid,
    UNIQUE (cpf),
    CHECK (cpf IS NULL OR cpf ~ '^[0-9]{11}$'),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.familia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    responsavel_id uuid,
    cadastrada_em timestamptz NOT NULL,
    observacao text,
    registro_origem_id uuid
);

CREATE TABLE dc.membro_familia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    familia_id uuid NOT NULL,
    pessoa_id uuid NOT NULL,
    parentesco text NOT NULL,
    inicio date NOT NULL,
    fim date,
    CHECK (length(btrim(parentesco)) > 0),
    CHECK (fim IS NULL OR fim >= inicio)
);

CREATE TABLE dc.condicao_vulnerabilidade (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    nome text NOT NULL,
    descricao text,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (codigo),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.pessoa_vulnerabilidade (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    pessoa_id uuid NOT NULL,
    condicao_id uuid NOT NULL,
    inicio date NOT NULL,
    fim date,
    natureza text NOT NULL,
    origem text NOT NULL,
    verificado_em timestamptz,
    verificador_id uuid,
    CHECK (natureza IN ('declarada','verificada')),
    CHECK (natureza <> 'verificada' OR (verificador_id IS NOT NULL AND verificado_em IS NOT NULL)),
    CHECK (length(btrim(natureza)) > 0),
    CHECK (length(btrim(origem)) > 0),
    CHECK (fim IS NULL OR fim >= inicio)
);

CREATE TABLE dc.local (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    logradouro text,
    numero text,
    complemento text,
    bairro text,
    municipio text NOT NULL,
    uf text NOT NULL,
    cep text,
    referencia text,
    ponto public.geometry(Point,4326),
    precisao_m numeric(18,3),
    origem text NOT NULL,
    CHECK (uf ~ '^[A-Z]{2}$'),
    CHECK (ponto IS NOT NULL OR NULLIF(btrim(logradouro),'') IS NOT NULL OR NULLIF(btrim(referencia),'') IS NOT NULL),
    CHECK (precisao_m IS NULL OR precisao_m >= 0),
    CHECK (length(btrim(municipio)) > 0),
    CHECK (length(btrim(uf)) > 0),
    CHECK (ponto IS NULL OR (public.ST_IsValid(ponto) AND NOT public.ST_IsEmpty(ponto))),
    CHECK (length(btrim(origem)) > 0)
);

CREATE TABLE dc.imovel (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    local_id uuid NOT NULL,
    tipo text NOT NULL,
    descricao text,
    referencia_cadastral text,
    CHECK (length(btrim(tipo)) > 0)
);

CREATE TABLE dc.residencia_familia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    familia_id uuid NOT NULL,
    imovel_id uuid NOT NULL,
    inicio date NOT NULL,
    fim date,
    natureza text NOT NULL,
    origem text NOT NULL,
    CHECK (natureza IN ('declarada','verificada')),
    CHECK (length(btrim(natureza)) > 0),
    CHECK (length(btrim(origem)) > 0),
    CHECK (fim IS NULL OR fim >= inicio)
);

CREATE TABLE dc.familia_ocorrencia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    familia_id uuid NOT NULL,
    ocorrencia_id uuid NOT NULL,
    moradores_declarados integer,
    necessidades text,
    registrado_em timestamptz NOT NULL,
    origem text NOT NULL,
    UNIQUE (familia_id,ocorrencia_id),
    CHECK (moradores_declarados IS NULL OR moradores_declarados >= 0),
    CHECK (length(btrim(origem)) > 0)
);

CREATE TABLE dc.pessoa_ocorrencia (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    pessoa_id uuid NOT NULL,
    ocorrencia_id uuid NOT NULL,
    papel text NOT NULL,
    registrado_em timestamptz NOT NULL,
    origem text NOT NULL,
    UNIQUE (pessoa_id,ocorrencia_id,papel),
    CHECK (papel IN ('solicitante','afetada','contato','testemunha','recebedor')),
    CHECK (length(btrim(papel)) > 0),
    CHECK (length(btrim(origem)) > 0)
);

CREATE TABLE dc.dano (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    ocorrencia_id uuid NOT NULL,
    imovel_id uuid,
    categoria text NOT NULL,
    descricao text NOT NULL,
    quantidade numeric(18,3),
    unidade text,
    natureza text NOT NULL,
    avaliado_em timestamptz,
    avaliador_id uuid,
    avaliacao text,
    CHECK (quantidade IS NULL OR (quantidade >= 0 AND unidade IS NOT NULL)),
    CHECK (natureza IN ('declarado','verificado')),
    CHECK (natureza <> 'verificado' OR (avaliador_id IS NOT NULL AND avaliado_em IS NOT NULL)),
    CHECK (categoria IN ('cobertura','estrutura','bens_domesticos','infraestrutura','outro')),
    CHECK (length(btrim(categoria)) > 0),
    CHECK (length(btrim(descricao)) > 0),
    CHECK (length(btrim(natureza)) > 0)
);

CREATE TABLE dc.arquivo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    chave_armazenamento text NOT NULL,
    nome_original text NOT NULL,
    mime_type text NOT NULL,
    tamanho_bytes integer NOT NULL,
    hash_conteudo text NOT NULL,
    recebido_em timestamptz NOT NULL,
    capturado_em timestamptz,
    origem text NOT NULL,
    situacao text NOT NULL DEFAULT 'recebido',
    registro_origem_id uuid,
    UNIQUE (chave_armazenamento),
    CHECK (tamanho_bytes >= 0),
    CHECK (hash_conteudo ~ '^[0-9a-f]{64}$'),
    CHECK (length(btrim(chave_armazenamento)) > 0),
    CHECK (length(btrim(nome_original)) > 0),
    CHECK (length(btrim(mime_type)) > 0),
    CHECK (length(btrim(hash_conteudo)) > 0),
    CHECK (length(btrim(origem)) > 0),
    CHECK (situacao IN ('recebido','disponivel','bloqueado','removido')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.ocorrencia_arquivo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    ocorrencia_id uuid NOT NULL,
    arquivo_id uuid NOT NULL,
    legenda text,
    UNIQUE (ocorrencia_id,arquivo_id)
);

CREATE TABLE dc.dano_arquivo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    dano_id uuid NOT NULL,
    arquivo_id uuid NOT NULL,
    legenda text,
    UNIQUE (dano_id,arquivo_id)
);

CREATE TABLE dc.vistoria (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    imovel_id uuid NOT NULL,
    equipe_id uuid,
    agendada_em timestamptz,
    realizada_em timestamptz,
    situacao text NOT NULL DEFAULT 'solicitada',
    conclusoes text,
    recomendacoes text,
    CHECK (situacao <> 'realizada' OR (realizada_em IS NOT NULL AND equipe_id IS NOT NULL AND conclusoes IS NOT NULL AND recomendacoes IS NOT NULL)),
    CHECK (situacao IN ('solicitada','agendada','realizada','cancelada')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.vistoria_arquivo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    vistoria_id uuid NOT NULL,
    arquivo_id uuid NOT NULL,
    legenda text,
    UNIQUE (vistoria_id,arquivo_id)
);

CREATE TABLE dc.solicitacao_laudo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    solicitante_id uuid NOT NULL,
    imovel_id uuid NOT NULL,
    finalidade text NOT NULL,
    solicitada_em timestamptz NOT NULL,
    situacao text NOT NULL DEFAULT 'solicitada',
    justificativa_decisao text,
    CHECK (length(btrim(finalidade)) > 0),
    CHECK (situacao IN ('solicitada','em_analise','deferida','indeferida','atendida','cancelada')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.documento_emitido (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    vistoria_id uuid,
    solicitacao_laudo_id uuid,
    tipo text NOT NULL,
    numero text NOT NULL,
    versao integer NOT NULL,
    emitido_em timestamptz NOT NULL,
    emissor_id uuid NOT NULL,
    arquivo_id uuid NOT NULL,
    substitui_id uuid,
    UNIQUE (tipo,numero,versao),
    UNIQUE (arquivo_id),
    UNIQUE (substitui_id),
    CHECK (tipo IN ('laudo','relatorio_vistoria','declaracao','outro')),
    CHECK (length(btrim(tipo)) > 0),
    CHECK (length(btrim(numero)) > 0),
    CHECK (versao > 0)
);

CREATE TABLE dc.orgao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    sigla text,
    tipo text NOT NULL,
    contato text,
    ativo boolean NOT NULL DEFAULT true,
    CHECK (length(btrim(nome)) > 0),
    CHECK (length(btrim(tipo)) > 0)
);

CREATE TABLE dc.usuario_interno (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    orgao_id uuid NOT NULL,
    pessoa_id uuid,
    identificador_autenticacao text NOT NULL,
    nome_exibicao text NOT NULL,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (identificador_autenticacao),
    CHECK (length(btrim(identificador_autenticacao)) > 0),
    CHECK (length(btrim(nome_exibicao)) > 0)
);

CREATE TABLE dc.equipe (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    orgao_id uuid NOT NULL,
    nome text NOT NULL,
    descricao text,
    ativo boolean NOT NULL DEFAULT true,
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.membro_equipe (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    equipe_id uuid NOT NULL,
    usuario_id uuid NOT NULL,
    inicio timestamptz NOT NULL,
    fim timestamptz,
    funcao text NOT NULL,
    CHECK (length(btrim(funcao)) > 0),
    CHECK (fim IS NULL OR fim >= inicio)
);

CREATE TABLE dc.fornecedor (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    documento text,
    contato text,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (documento),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.material (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    nome text NOT NULL,
    descricao text,
    unidade text NOT NULL,
    fracionavel boolean NOT NULL DEFAULT true,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (codigo),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (length(btrim(nome)) > 0),
    CHECK (length(btrim(unidade)) > 0)
);

CREATE TABLE dc.deposito (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    local_id uuid NOT NULL,
    orgao_id uuid NOT NULL,
    ativo boolean NOT NULL DEFAULT true,
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.movimentacao_estoque (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    tipo text NOT NULL,
    origem_deposito_id uuid,
    destino_deposito_id uuid,
    fornecedor_id uuid,
    responsavel_id uuid NOT NULL,
    efetivada_em timestamptz NOT NULL,
    motivo text NOT NULL,
    entrega_devolucao_id uuid,
    compensa_id uuid,
    CHECK ((tipo IN ('entrada','ajuste_entrada','devolucao') AND origem_deposito_id IS NULL AND destino_deposito_id IS NOT NULL) OR (tipo IN ('saida','ajuste_saida') AND origem_deposito_id IS NOT NULL AND destino_deposito_id IS NULL) OR (tipo = 'transferencia' AND origem_deposito_id IS NOT NULL AND destino_deposito_id IS NOT NULL AND origem_deposito_id <> destino_deposito_id)),
    CHECK ((tipo = 'devolucao') = (entrega_devolucao_id IS NOT NULL)),
    CHECK (tipo IN ('entrada','saida','transferencia','ajuste_entrada','ajuste_saida','devolucao')),
    CHECK (length(btrim(tipo)) > 0),
    CHECK (length(btrim(motivo)) > 0)
);

CREATE TABLE dc.item_movimentacao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    movimentacao_id uuid NOT NULL,
    material_id uuid NOT NULL,
    quantidade numeric(18,3) NOT NULL,
    UNIQUE (movimentacao_id,material_id),
    CHECK (quantidade > 0)
);

CREATE TABLE dc.entrega (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    protocolo_id uuid NOT NULL,
    familia_ocorrencia_id uuid NOT NULL,
    situacao text NOT NULL DEFAULT 'planejada',
    prevista_em timestamptz,
    realizada_em timestamptz,
    responsavel_id uuid,
    recebedor_id uuid,
    comprovante_id uuid,
    movimentacao_saida_id uuid,
    motivo_cancelamento text,
    UNIQUE (movimentacao_saida_id),
    CHECK ((situacao = 'realizada' AND realizada_em IS NOT NULL AND responsavel_id IS NOT NULL AND recebedor_id IS NOT NULL AND comprovante_id IS NOT NULL AND movimentacao_saida_id IS NOT NULL) OR (situacao <> 'realizada' AND movimentacao_saida_id IS NULL AND realizada_em IS NULL)),
    CHECK (situacao <> 'cancelada' OR NULLIF(btrim(motivo_cancelamento),'') IS NOT NULL),
    CHECK (situacao IN ('planejada','realizada','cancelada')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.item_entrega (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    entrega_id uuid NOT NULL,
    material_id uuid NOT NULL,
    quantidade_planejada numeric(18,3) NOT NULL,
    quantidade_entregue numeric(18,3) NOT NULL DEFAULT 0,
    UNIQUE (entrega_id,material_id),
    CHECK (quantidade_planejada > 0 AND quantidade_entregue >= 0 AND quantidade_entregue <= quantidade_planejada)
);

CREATE TABLE dc.fonte_dados (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    organizacao text,
    referencia text,
    descricao text,
    ativo boolean NOT NULL DEFAULT true,
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.area_geografica (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    categoria text NOT NULL,
    geometria public.geometry(Geometry,4326) NOT NULL,
    fonte_id uuid NOT NULL,
    emitida_em timestamptz NOT NULL,
    valida_desde timestamptz NOT NULL,
    valida_ate timestamptz,
    substitui_id uuid,
    publicavel boolean NOT NULL,
    CHECK (length(btrim(nome)) > 0),
    CHECK (categoria IN ('risco_enchente','risco_geologico','vento_previsto','area_atingida','outra')),
    CHECK (length(btrim(categoria)) > 0),
    CHECK (geometria IS NULL OR (public.ST_IsValid(geometria) AND NOT public.ST_IsEmpty(geometria))),
    CHECK (public.GeometryType(geometria) IN ('POINT','LINESTRING','MULTIPOLYGON')),
    CHECK (valida_ate IS NULL OR valida_ate >= valida_desde)
);

CREATE TABLE dc.evento_area (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    evento_id uuid NOT NULL,
    area_id uuid NOT NULL,
    natureza text NOT NULL,
    UNIQUE (evento_id,area_id,natureza),
    CHECK (natureza IN ('prevista','atingida')),
    CHECK (length(btrim(natureza)) > 0)
);

CREATE TABLE dc.abrigo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    nome text NOT NULL,
    local_id uuid NOT NULL,
    orgao_id uuid NOT NULL,
    capacidade_cadastrada integer NOT NULL,
    contato_publico text,
    ativo boolean NOT NULL DEFAULT true,
    CHECK (capacidade_cadastrada >= 0),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.operacao_abrigo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    abrigo_id uuid NOT NULL,
    evento_id uuid,
    inicio timestamptz NOT NULL,
    fim timestamptz,
    capacidade_operacional integer NOT NULL,
    situacao text NOT NULL DEFAULT 'aberta',
    CHECK (capacidade_operacional >= 0),
    CHECK ((situacao = 'encerrada') = (fim IS NOT NULL)),
    CHECK (situacao IN ('aberta','encerrada')),
    CHECK (length(btrim(situacao)) > 0),
    CHECK (fim IS NULL OR fim >= inicio)
);

CREATE TABLE dc.acolhimento (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    operacao_abrigo_id uuid NOT NULL,
    familia_id uuid NOT NULL,
    entrada_em timestamptz NOT NULL,
    saida_em timestamptz,
    observacao text,
    CHECK (saida_em IS NULL OR saida_em >= entrada_em)
);

CREATE TABLE dc.pessoa_acolhida (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    acolhimento_id uuid NOT NULL,
    pessoa_id uuid NOT NULL,
    entrada_em timestamptz NOT NULL,
    saida_em timestamptz,
    CHECK (saida_em IS NULL OR saida_em >= entrada_em)
);

CREATE TABLE dc.observacao_ambiental (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    fonte_id uuid NOT NULL,
    variavel text NOT NULL,
    valor numeric(18,3) NOT NULL,
    unidade text NOT NULL,
    localizacao public.geometry(Geometry,4326) NOT NULL,
    observado_em timestamptz NOT NULL,
    recebido_em timestamptz NOT NULL,
    referencia_externa text,
    CHECK (length(btrim(variavel)) > 0),
    CHECK (length(btrim(unidade)) > 0),
    CHECK (localizacao IS NULL OR (public.ST_IsValid(localizacao) AND NOT public.ST_IsEmpty(localizacao))),
    CHECK (public.GeometryType(localizacao) IN ('POINT','MULTIPOLYGON'))
);

CREATE TABLE dc.previsao_ambiental (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    fonte_id uuid NOT NULL,
    variavel text NOT NULL,
    valor numeric(18,3) NOT NULL,
    unidade text NOT NULL,
    localizacao public.geometry(Geometry,4326) NOT NULL,
    emitida_em timestamptz NOT NULL,
    valida_desde timestamptz NOT NULL,
    valida_ate timestamptz NOT NULL,
    referencia_externa text,
    CHECK (length(btrim(variavel)) > 0),
    CHECK (length(btrim(unidade)) > 0),
    CHECK (localizacao IS NULL OR (public.ST_IsValid(localizacao) AND NOT public.ST_IsEmpty(localizacao))),
    CHECK (public.GeometryType(localizacao) IN ('POINT','LINESTRING','MULTIPOLYGON')),
    CHECK (valida_ate IS NULL OR valida_ate >= valida_desde)
);

CREATE TABLE dc.alerta_publico (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    fonte_id uuid NOT NULL,
    titulo text NOT NULL,
    mensagem text NOT NULL,
    severidade text NOT NULL,
    situacao text NOT NULL DEFAULT 'rascunho',
    emitido_em timestamptz NOT NULL,
    valido_desde timestamptz NOT NULL,
    valido_ate timestamptz NOT NULL,
    publicado_em timestamptz,
    publicador_id uuid,
    substitui_id uuid,
    CHECK (situacao <> 'publicado' OR (publicado_em IS NOT NULL AND publicador_id IS NOT NULL)),
    CHECK (length(btrim(titulo)) > 0),
    CHECK (length(btrim(mensagem)) > 0),
    CHECK (severidade IN ('informativo','atencao','alerta','emergencia')),
    CHECK (length(btrim(severidade)) > 0),
    CHECK (situacao IN ('rascunho','publicado','retirado')),
    CHECK (length(btrim(situacao)) > 0),
    CHECK (valido_ate IS NULL OR valido_ate >= valido_desde)
);

CREATE TABLE dc.alerta_area (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    alerta_id uuid NOT NULL,
    area_id uuid NOT NULL,
    UNIQUE (alerta_id,area_id)
);

CREATE TABLE dc.alerta_evento (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    alerta_id uuid NOT NULL,
    evento_id uuid NOT NULL,
    UNIQUE (alerta_id,evento_id)
);

CREATE TABLE dc.sistema_origem (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    nome text NOT NULL,
    descricao text,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (codigo),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.lote_importacao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    sistema_origem_id uuid NOT NULL,
    chave_lote text NOT NULL,
    recebido_em timestamptz NOT NULL,
    concluido_em timestamptz,
    situacao text NOT NULL DEFAULT 'recebido',
    erro_resumido text,
    UNIQUE (sistema_origem_id,chave_lote),
    CHECK (length(btrim(chave_lote)) > 0),
    CHECK (situacao IN ('recebido','processando','concluido','concluido_com_pendencias')),
    CHECK (length(btrim(situacao)) > 0)
);

CREATE TABLE dc.registro_externo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    sistema_origem_id uuid NOT NULL,
    tipo_objeto text NOT NULL,
    chave_externa text NOT NULL,
    UNIQUE (sistema_origem_id,tipo_objeto,chave_externa),
    CHECK (length(btrim(tipo_objeto)) > 0),
    CHECK (length(btrim(chave_externa)) > 0)
);

CREATE TABLE dc.registro_importado (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    registro_externo_id uuid NOT NULL,
    lote_id uuid NOT NULL,
    versao_origem text NOT NULL,
    hash_conteudo text NOT NULL,
    referencia_payload text NOT NULL,
    recebido_em timestamptz NOT NULL,
    processado_em timestamptz,
    situacao text NOT NULL DEFAULT 'recebido',
    tentativas integer NOT NULL DEFAULT 0,
    erro_resumido text,
    UNIQUE (registro_externo_id,versao_origem),
    CHECK (tentativas >= 0),
    CHECK (hash_conteudo ~ '^[0-9a-f]{64}$'),
    CHECK (length(btrim(versao_origem)) > 0),
    CHECK (length(btrim(hash_conteudo)) > 0),
    CHECK (length(btrim(referencia_payload)) > 0),
    CHECK (situacao IN ('recebido','processando','processado','revisao','erro')),
    CHECK (length(btrim(situacao)) > 0),
    CHECK (processado_em IS NULL OR processado_em >= recebido_em)
);

CREATE TABLE dc.vinculo_importacao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    registro_importado_id uuid NOT NULL,
    pessoa_id uuid,
    familia_id uuid,
    ocorrencia_id uuid,
    arquivo_id uuid,
    acao text NOT NULL,
    aplicado_em timestamptz NOT NULL,
    CHECK (num_nonnulls(pessoa_id,familia_id,ocorrencia_id,arquivo_id) = 1),
    CHECK (acao IN ('criado','atualizado','vinculado')),
    CHECK (length(btrim(acao)) > 0)
);

CREATE TABLE dc.consulta_cad_unico (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    sistema_origem_id uuid NOT NULL,
    pessoa_id uuid,
    familia_id uuid,
    solicitada_em timestamptz NOT NULL,
    respondida_em timestamptz,
    solicitante_id uuid,
    referencia_externa text,
    resultado text NOT NULL DEFAULT 'pendente',
    referencia_resposta text,
    resumo text,
    CHECK (num_nonnulls(pessoa_id,familia_id) = 1),
    CHECK (resultado <> 'localizado' OR (referencia_resposta IS NOT NULL AND respondida_em IS NOT NULL)),
    CHECK (resultado IN ('pendente','localizado','nao_localizado','indisponivel','erro')),
    CHECK (length(btrim(resultado)) > 0),
    CHECK (respondida_em IS NULL OR respondida_em >= solicitada_em)
);

CREATE TABLE dc.perfil_acesso (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    nome text NOT NULL,
    descricao text,
    ativo boolean NOT NULL DEFAULT true,
    UNIQUE (codigo),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (length(btrim(nome)) > 0)
);

CREATE TABLE dc.permissao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    codigo text NOT NULL,
    descricao text NOT NULL,
    UNIQUE (codigo),
    CHECK (length(btrim(codigo)) > 0),
    CHECK (length(btrim(descricao)) > 0)
);

CREATE TABLE dc.usuario_perfil (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    usuario_id uuid NOT NULL,
    perfil_id uuid NOT NULL,
    UNIQUE (usuario_id,perfil_id)
);

CREATE TABLE dc.perfil_permissao (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    perfil_id uuid NOT NULL,
    permissao_id uuid NOT NULL,
    UNIQUE (perfil_id,permissao_id)
);

CREATE TABLE dc.auditoria (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    usuario_id uuid,
    sistema_origem_id uuid,
    ator_externo_id text,
    acao text NOT NULL,
    entidade text NOT NULL,
    registro_id uuid NOT NULL,
    ocorrido_em timestamptz NOT NULL,
    motivo text,
    campos_alterados text,
    correlacao text,
    CHECK (usuario_id IS NOT NULL OR sistema_origem_id IS NOT NULL OR ator_externo_id IS NOT NULL),
    CHECK (length(btrim(acao)) > 0),
    CHECK (length(btrim(entidade)) > 0)
);

CREATE TABLE dc.historico_dado (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    criado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    atualizado_em timestamptz NOT NULL DEFAULT clock_timestamp(),
    auditoria_id uuid NOT NULL,
    campo text NOT NULL,
    valor_anterior text,
    valor_novo text,
    CHECK (num_nonnulls(valor_anterior,valor_novo) >= 1),
    CHECK (length(btrim(campo)) > 0)
);

ALTER TABLE dc.evento_tipo ADD CONSTRAINT fk_evento_tipo_evento FOREIGN KEY (evento_id) REFERENCES dc.evento_desastre(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.evento_tipo ADD CONSTRAINT fk_evento_tipo_tipo_ocorrencia FOREIGN KEY (tipo_ocorrencia_id) REFERENCES dc.tipo_ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia ADD CONSTRAINT fk_ocorrencia_tipo_ocorrencia FOREIGN KEY (tipo_ocorrencia_id) REFERENCES dc.tipo_ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia ADD CONSTRAINT fk_ocorrencia_evento FOREIGN KEY (evento_id) REFERENCES dc.evento_desastre(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia ADD CONSTRAINT fk_ocorrencia_local FOREIGN KEY (local_id) REFERENCES dc.local(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia ADD CONSTRAINT fk_ocorrencia_imovel FOREIGN KEY (imovel_id) REFERENCES dc.imovel(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia ADD CONSTRAINT fk_ocorrencia_registro_origem FOREIGN KEY (registro_origem_id) REFERENCES dc.registro_importado(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.protocolo ADD CONSTRAINT fk_protocolo_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES dc.ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.protocolo ADD CONSTRAINT fk_protocolo_responsavel FOREIGN KEY (responsavel_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.historico_protocolo ADD CONSTRAINT fk_historico_protocolo_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.historico_protocolo ADD CONSTRAINT fk_historico_protocolo_autor FOREIGN KEY (autor_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.encaminhamento ADD CONSTRAINT fk_encaminhamento_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.encaminhamento ADD CONSTRAINT fk_encaminhamento_orgao FOREIGN KEY (orgao_id) REFERENCES dc.orgao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.encaminhamento ADD CONSTRAINT fk_encaminhamento_responsavel FOREIGN KEY (responsavel_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.tarefa_atendimento ADD CONSTRAINT fk_tarefa_atendimento_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.tarefa_atendimento ADD CONSTRAINT fk_tarefa_atendimento_encaminhamento FOREIGN KEY (encaminhamento_id) REFERENCES dc.encaminhamento(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.tarefa_atendimento ADD CONSTRAINT fk_tarefa_atendimento_etapa_procedimento FOREIGN KEY (etapa_procedimento_id) REFERENCES dc.etapa_procedimento(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.tarefa_atendimento ADD CONSTRAINT fk_tarefa_atendimento_equipe FOREIGN KEY (equipe_id) REFERENCES dc.equipe(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.tarefa_atendimento ADD CONSTRAINT fk_tarefa_atendimento_responsavel FOREIGN KEY (responsavel_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.etapa_procedimento ADD CONSTRAINT fk_etapa_procedimento_procedimento FOREIGN KEY (procedimento_id) REFERENCES dc.procedimento_operacional(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.etapa_procedimento ADD CONSTRAINT fk_etapa_procedimento_orgao_sugerido FOREIGN KEY (orgao_sugerido_id) REFERENCES dc.orgao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa ADD CONSTRAINT fk_pessoa_registro_origem FOREIGN KEY (registro_origem_id) REFERENCES dc.registro_importado(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.familia ADD CONSTRAINT fk_familia_responsavel FOREIGN KEY (responsavel_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.familia ADD CONSTRAINT fk_familia_registro_origem FOREIGN KEY (registro_origem_id) REFERENCES dc.registro_importado(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.membro_familia ADD CONSTRAINT fk_membro_familia_familia FOREIGN KEY (familia_id) REFERENCES dc.familia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.membro_familia ADD CONSTRAINT fk_membro_familia_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_vulnerabilidade ADD CONSTRAINT fk_pessoa_vulnerabilidade_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_vulnerabilidade ADD CONSTRAINT fk_pessoa_vulnerabilidade_condicao FOREIGN KEY (condicao_id) REFERENCES dc.condicao_vulnerabilidade(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_vulnerabilidade ADD CONSTRAINT fk_pessoa_vulnerabilidade_verificador FOREIGN KEY (verificador_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.imovel ADD CONSTRAINT fk_imovel_local FOREIGN KEY (local_id) REFERENCES dc.local(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.residencia_familia ADD CONSTRAINT fk_residencia_familia_familia FOREIGN KEY (familia_id) REFERENCES dc.familia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.residencia_familia ADD CONSTRAINT fk_residencia_familia_imovel FOREIGN KEY (imovel_id) REFERENCES dc.imovel(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.familia_ocorrencia ADD CONSTRAINT fk_familia_ocorrencia_familia FOREIGN KEY (familia_id) REFERENCES dc.familia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.familia_ocorrencia ADD CONSTRAINT fk_familia_ocorrencia_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES dc.ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_ocorrencia ADD CONSTRAINT fk_pessoa_ocorrencia_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_ocorrencia ADD CONSTRAINT fk_pessoa_ocorrencia_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES dc.ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.dano ADD CONSTRAINT fk_dano_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES dc.ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.dano ADD CONSTRAINT fk_dano_imovel FOREIGN KEY (imovel_id) REFERENCES dc.imovel(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.dano ADD CONSTRAINT fk_dano_avaliador FOREIGN KEY (avaliador_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.arquivo ADD CONSTRAINT fk_arquivo_registro_origem FOREIGN KEY (registro_origem_id) REFERENCES dc.registro_importado(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia_arquivo ADD CONSTRAINT fk_ocorrencia_arquivo_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES dc.ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.ocorrencia_arquivo ADD CONSTRAINT fk_ocorrencia_arquivo_arquivo FOREIGN KEY (arquivo_id) REFERENCES dc.arquivo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.dano_arquivo ADD CONSTRAINT fk_dano_arquivo_dano FOREIGN KEY (dano_id) REFERENCES dc.dano(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.dano_arquivo ADD CONSTRAINT fk_dano_arquivo_arquivo FOREIGN KEY (arquivo_id) REFERENCES dc.arquivo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vistoria ADD CONSTRAINT fk_vistoria_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vistoria ADD CONSTRAINT fk_vistoria_imovel FOREIGN KEY (imovel_id) REFERENCES dc.imovel(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vistoria ADD CONSTRAINT fk_vistoria_equipe FOREIGN KEY (equipe_id) REFERENCES dc.equipe(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vistoria_arquivo ADD CONSTRAINT fk_vistoria_arquivo_vistoria FOREIGN KEY (vistoria_id) REFERENCES dc.vistoria(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vistoria_arquivo ADD CONSTRAINT fk_vistoria_arquivo_arquivo FOREIGN KEY (arquivo_id) REFERENCES dc.arquivo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.solicitacao_laudo ADD CONSTRAINT fk_solicitacao_laudo_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.solicitacao_laudo ADD CONSTRAINT fk_solicitacao_laudo_solicitante FOREIGN KEY (solicitante_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.solicitacao_laudo ADD CONSTRAINT fk_solicitacao_laudo_imovel FOREIGN KEY (imovel_id) REFERENCES dc.imovel(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.documento_emitido ADD CONSTRAINT fk_documento_emitido_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.documento_emitido ADD CONSTRAINT fk_documento_emitido_vistoria FOREIGN KEY (vistoria_id) REFERENCES dc.vistoria(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.documento_emitido ADD CONSTRAINT fk_documento_emitido_solicitacao_laudo FOREIGN KEY (solicitacao_laudo_id) REFERENCES dc.solicitacao_laudo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.documento_emitido ADD CONSTRAINT fk_documento_emitido_emissor FOREIGN KEY (emissor_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.documento_emitido ADD CONSTRAINT fk_documento_emitido_arquivo FOREIGN KEY (arquivo_id) REFERENCES dc.arquivo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.documento_emitido ADD CONSTRAINT fk_documento_emitido_substitui FOREIGN KEY (substitui_id) REFERENCES dc.documento_emitido(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.usuario_interno ADD CONSTRAINT fk_usuario_interno_orgao FOREIGN KEY (orgao_id) REFERENCES dc.orgao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.usuario_interno ADD CONSTRAINT fk_usuario_interno_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.equipe ADD CONSTRAINT fk_equipe_orgao FOREIGN KEY (orgao_id) REFERENCES dc.orgao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.membro_equipe ADD CONSTRAINT fk_membro_equipe_equipe FOREIGN KEY (equipe_id) REFERENCES dc.equipe(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.membro_equipe ADD CONSTRAINT fk_membro_equipe_usuario FOREIGN KEY (usuario_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.deposito ADD CONSTRAINT fk_deposito_local FOREIGN KEY (local_id) REFERENCES dc.local(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.deposito ADD CONSTRAINT fk_deposito_orgao FOREIGN KEY (orgao_id) REFERENCES dc.orgao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.movimentacao_estoque ADD CONSTRAINT fk_movimentacao_estoque_origem_deposito FOREIGN KEY (origem_deposito_id) REFERENCES dc.deposito(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.movimentacao_estoque ADD CONSTRAINT fk_movimentacao_estoque_destino_deposito FOREIGN KEY (destino_deposito_id) REFERENCES dc.deposito(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.movimentacao_estoque ADD CONSTRAINT fk_movimentacao_estoque_fornecedor FOREIGN KEY (fornecedor_id) REFERENCES dc.fornecedor(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.movimentacao_estoque ADD CONSTRAINT fk_movimentacao_estoque_responsavel FOREIGN KEY (responsavel_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.movimentacao_estoque ADD CONSTRAINT fk_movimentacao_estoque_entrega_devolucao FOREIGN KEY (entrega_devolucao_id) REFERENCES dc.entrega(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.movimentacao_estoque ADD CONSTRAINT fk_movimentacao_estoque_compensa FOREIGN KEY (compensa_id) REFERENCES dc.movimentacao_estoque(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.item_movimentacao ADD CONSTRAINT fk_item_movimentacao_movimentacao FOREIGN KEY (movimentacao_id) REFERENCES dc.movimentacao_estoque(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.item_movimentacao ADD CONSTRAINT fk_item_movimentacao_material FOREIGN KEY (material_id) REFERENCES dc.material(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.entrega ADD CONSTRAINT fk_entrega_protocolo FOREIGN KEY (protocolo_id) REFERENCES dc.protocolo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.entrega ADD CONSTRAINT fk_entrega_familia_ocorrencia FOREIGN KEY (familia_ocorrencia_id) REFERENCES dc.familia_ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.entrega ADD CONSTRAINT fk_entrega_responsavel FOREIGN KEY (responsavel_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.entrega ADD CONSTRAINT fk_entrega_recebedor FOREIGN KEY (recebedor_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.entrega ADD CONSTRAINT fk_entrega_comprovante FOREIGN KEY (comprovante_id) REFERENCES dc.arquivo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.entrega ADD CONSTRAINT fk_entrega_movimentacao_saida FOREIGN KEY (movimentacao_saida_id) REFERENCES dc.movimentacao_estoque(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.item_entrega ADD CONSTRAINT fk_item_entrega_entrega FOREIGN KEY (entrega_id) REFERENCES dc.entrega(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.item_entrega ADD CONSTRAINT fk_item_entrega_material FOREIGN KEY (material_id) REFERENCES dc.material(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.area_geografica ADD CONSTRAINT fk_area_geografica_fonte FOREIGN KEY (fonte_id) REFERENCES dc.fonte_dados(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.area_geografica ADD CONSTRAINT fk_area_geografica_substitui FOREIGN KEY (substitui_id) REFERENCES dc.area_geografica(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.evento_area ADD CONSTRAINT fk_evento_area_evento FOREIGN KEY (evento_id) REFERENCES dc.evento_desastre(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.evento_area ADD CONSTRAINT fk_evento_area_area FOREIGN KEY (area_id) REFERENCES dc.area_geografica(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.abrigo ADD CONSTRAINT fk_abrigo_local FOREIGN KEY (local_id) REFERENCES dc.local(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.abrigo ADD CONSTRAINT fk_abrigo_orgao FOREIGN KEY (orgao_id) REFERENCES dc.orgao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.operacao_abrigo ADD CONSTRAINT fk_operacao_abrigo_abrigo FOREIGN KEY (abrigo_id) REFERENCES dc.abrigo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.operacao_abrigo ADD CONSTRAINT fk_operacao_abrigo_evento FOREIGN KEY (evento_id) REFERENCES dc.evento_desastre(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.acolhimento ADD CONSTRAINT fk_acolhimento_operacao_abrigo FOREIGN KEY (operacao_abrigo_id) REFERENCES dc.operacao_abrigo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.acolhimento ADD CONSTRAINT fk_acolhimento_familia FOREIGN KEY (familia_id) REFERENCES dc.familia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_acolhida ADD CONSTRAINT fk_pessoa_acolhida_acolhimento FOREIGN KEY (acolhimento_id) REFERENCES dc.acolhimento(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.pessoa_acolhida ADD CONSTRAINT fk_pessoa_acolhida_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.observacao_ambiental ADD CONSTRAINT fk_observacao_ambiental_fonte FOREIGN KEY (fonte_id) REFERENCES dc.fonte_dados(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.previsao_ambiental ADD CONSTRAINT fk_previsao_ambiental_fonte FOREIGN KEY (fonte_id) REFERENCES dc.fonte_dados(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_publico ADD CONSTRAINT fk_alerta_publico_fonte FOREIGN KEY (fonte_id) REFERENCES dc.fonte_dados(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_publico ADD CONSTRAINT fk_alerta_publico_publicador FOREIGN KEY (publicador_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_publico ADD CONSTRAINT fk_alerta_publico_substitui FOREIGN KEY (substitui_id) REFERENCES dc.alerta_publico(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_area ADD CONSTRAINT fk_alerta_area_alerta FOREIGN KEY (alerta_id) REFERENCES dc.alerta_publico(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_area ADD CONSTRAINT fk_alerta_area_area FOREIGN KEY (area_id) REFERENCES dc.area_geografica(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_evento ADD CONSTRAINT fk_alerta_evento_alerta FOREIGN KEY (alerta_id) REFERENCES dc.alerta_publico(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.alerta_evento ADD CONSTRAINT fk_alerta_evento_evento FOREIGN KEY (evento_id) REFERENCES dc.evento_desastre(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.lote_importacao ADD CONSTRAINT fk_lote_importacao_sistema_origem FOREIGN KEY (sistema_origem_id) REFERENCES dc.sistema_origem(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.registro_externo ADD CONSTRAINT fk_registro_externo_sistema_origem FOREIGN KEY (sistema_origem_id) REFERENCES dc.sistema_origem(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.registro_importado ADD CONSTRAINT fk_registro_importado_registro_externo FOREIGN KEY (registro_externo_id) REFERENCES dc.registro_externo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.registro_importado ADD CONSTRAINT fk_registro_importado_lote FOREIGN KEY (lote_id) REFERENCES dc.lote_importacao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vinculo_importacao ADD CONSTRAINT fk_vinculo_importacao_registro_importado FOREIGN KEY (registro_importado_id) REFERENCES dc.registro_importado(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vinculo_importacao ADD CONSTRAINT fk_vinculo_importacao_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vinculo_importacao ADD CONSTRAINT fk_vinculo_importacao_familia FOREIGN KEY (familia_id) REFERENCES dc.familia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vinculo_importacao ADD CONSTRAINT fk_vinculo_importacao_ocorrencia FOREIGN KEY (ocorrencia_id) REFERENCES dc.ocorrencia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.vinculo_importacao ADD CONSTRAINT fk_vinculo_importacao_arquivo FOREIGN KEY (arquivo_id) REFERENCES dc.arquivo(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.consulta_cad_unico ADD CONSTRAINT fk_consulta_cad_unico_sistema_origem FOREIGN KEY (sistema_origem_id) REFERENCES dc.sistema_origem(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.consulta_cad_unico ADD CONSTRAINT fk_consulta_cad_unico_pessoa FOREIGN KEY (pessoa_id) REFERENCES dc.pessoa(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.consulta_cad_unico ADD CONSTRAINT fk_consulta_cad_unico_familia FOREIGN KEY (familia_id) REFERENCES dc.familia(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.consulta_cad_unico ADD CONSTRAINT fk_consulta_cad_unico_solicitante FOREIGN KEY (solicitante_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.usuario_perfil ADD CONSTRAINT fk_usuario_perfil_usuario FOREIGN KEY (usuario_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.usuario_perfil ADD CONSTRAINT fk_usuario_perfil_perfil FOREIGN KEY (perfil_id) REFERENCES dc.perfil_acesso(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.perfil_permissao ADD CONSTRAINT fk_perfil_permissao_perfil FOREIGN KEY (perfil_id) REFERENCES dc.perfil_acesso(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.perfil_permissao ADD CONSTRAINT fk_perfil_permissao_permissao FOREIGN KEY (permissao_id) REFERENCES dc.permissao(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.auditoria ADD CONSTRAINT fk_auditoria_usuario FOREIGN KEY (usuario_id) REFERENCES dc.usuario_interno(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.auditoria ADD CONSTRAINT fk_auditoria_sistema_origem FOREIGN KEY (sistema_origem_id) REFERENCES dc.sistema_origem(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;
ALTER TABLE dc.historico_dado ADD CONSTRAINT fk_historico_dado_auditoria FOREIGN KEY (auditoria_id) REFERENCES dc.auditoria(id) ON DELETE RESTRICT DEFERRABLE INITIALLY IMMEDIATE;

CREATE INDEX ON dc.evento_tipo (evento_id);
CREATE INDEX ON dc.evento_tipo (tipo_ocorrencia_id);
CREATE INDEX ON dc.ocorrencia (tipo_ocorrencia_id);
CREATE INDEX ON dc.ocorrencia (evento_id);
CREATE INDEX ON dc.ocorrencia (local_id);
CREATE INDEX ON dc.ocorrencia (imovel_id);
CREATE INDEX ON dc.ocorrencia (registro_origem_id);
CREATE INDEX ON dc.protocolo (ocorrencia_id);
CREATE INDEX ON dc.protocolo (responsavel_id);
CREATE INDEX ON dc.historico_protocolo (protocolo_id);
CREATE INDEX ON dc.historico_protocolo (autor_id);
CREATE INDEX ON dc.encaminhamento (protocolo_id);
CREATE INDEX ON dc.encaminhamento (orgao_id);
CREATE INDEX ON dc.encaminhamento (responsavel_id);
CREATE INDEX ON dc.tarefa_atendimento (protocolo_id);
CREATE INDEX ON dc.tarefa_atendimento (encaminhamento_id);
CREATE INDEX ON dc.tarefa_atendimento (etapa_procedimento_id);
CREATE INDEX ON dc.tarefa_atendimento (equipe_id);
CREATE INDEX ON dc.tarefa_atendimento (responsavel_id);
CREATE INDEX ON dc.etapa_procedimento (procedimento_id);
CREATE INDEX ON dc.etapa_procedimento (orgao_sugerido_id);
CREATE INDEX ON dc.pessoa (registro_origem_id);
CREATE INDEX ON dc.familia (responsavel_id);
CREATE INDEX ON dc.familia (registro_origem_id);
CREATE INDEX ON dc.membro_familia (familia_id);
CREATE INDEX ON dc.membro_familia (pessoa_id);
CREATE INDEX ON dc.pessoa_vulnerabilidade (pessoa_id);
CREATE INDEX ON dc.pessoa_vulnerabilidade (condicao_id);
CREATE INDEX ON dc.pessoa_vulnerabilidade (verificador_id);
CREATE INDEX ON dc.local USING gist (ponto);
CREATE INDEX ON dc.imovel (local_id);
CREATE INDEX ON dc.residencia_familia (familia_id);
CREATE INDEX ON dc.residencia_familia (imovel_id);
CREATE INDEX ON dc.familia_ocorrencia (familia_id);
CREATE INDEX ON dc.familia_ocorrencia (ocorrencia_id);
CREATE INDEX ON dc.pessoa_ocorrencia (pessoa_id);
CREATE INDEX ON dc.pessoa_ocorrencia (ocorrencia_id);
CREATE INDEX ON dc.dano (ocorrencia_id);
CREATE INDEX ON dc.dano (imovel_id);
CREATE INDEX ON dc.dano (avaliador_id);
CREATE INDEX ON dc.arquivo (registro_origem_id);
CREATE INDEX ON dc.ocorrencia_arquivo (ocorrencia_id);
CREATE INDEX ON dc.ocorrencia_arquivo (arquivo_id);
CREATE INDEX ON dc.dano_arquivo (dano_id);
CREATE INDEX ON dc.dano_arquivo (arquivo_id);
CREATE INDEX ON dc.vistoria (protocolo_id);
CREATE INDEX ON dc.vistoria (imovel_id);
CREATE INDEX ON dc.vistoria (equipe_id);
CREATE INDEX ON dc.vistoria_arquivo (vistoria_id);
CREATE INDEX ON dc.vistoria_arquivo (arquivo_id);
CREATE INDEX ON dc.solicitacao_laudo (protocolo_id);
CREATE INDEX ON dc.solicitacao_laudo (solicitante_id);
CREATE INDEX ON dc.solicitacao_laudo (imovel_id);
CREATE INDEX ON dc.documento_emitido (protocolo_id);
CREATE INDEX ON dc.documento_emitido (vistoria_id);
CREATE INDEX ON dc.documento_emitido (solicitacao_laudo_id);
CREATE INDEX ON dc.documento_emitido (emissor_id);
CREATE INDEX ON dc.documento_emitido (arquivo_id);
CREATE INDEX ON dc.documento_emitido (substitui_id);
CREATE INDEX ON dc.usuario_interno (orgao_id);
CREATE INDEX ON dc.usuario_interno (pessoa_id);
CREATE INDEX ON dc.equipe (orgao_id);
CREATE INDEX ON dc.membro_equipe (equipe_id);
CREATE INDEX ON dc.membro_equipe (usuario_id);
CREATE INDEX ON dc.deposito (local_id);
CREATE INDEX ON dc.deposito (orgao_id);
CREATE INDEX ON dc.movimentacao_estoque (origem_deposito_id);
CREATE INDEX ON dc.movimentacao_estoque (destino_deposito_id);
CREATE INDEX ON dc.movimentacao_estoque (fornecedor_id);
CREATE INDEX ON dc.movimentacao_estoque (responsavel_id);
CREATE INDEX ON dc.movimentacao_estoque (entrega_devolucao_id);
CREATE INDEX ON dc.movimentacao_estoque (compensa_id);
CREATE INDEX ON dc.item_movimentacao (movimentacao_id);
CREATE INDEX ON dc.item_movimentacao (material_id);
CREATE INDEX ON dc.entrega (protocolo_id);
CREATE INDEX ON dc.entrega (familia_ocorrencia_id);
CREATE INDEX ON dc.entrega (responsavel_id);
CREATE INDEX ON dc.entrega (recebedor_id);
CREATE INDEX ON dc.entrega (comprovante_id);
CREATE INDEX ON dc.entrega (movimentacao_saida_id);
CREATE INDEX ON dc.item_entrega (entrega_id);
CREATE INDEX ON dc.item_entrega (material_id);
CREATE INDEX ON dc.area_geografica USING gist (geometria);
CREATE INDEX ON dc.area_geografica (fonte_id);
CREATE INDEX ON dc.area_geografica (substitui_id);
CREATE INDEX ON dc.evento_area (evento_id);
CREATE INDEX ON dc.evento_area (area_id);
CREATE INDEX ON dc.abrigo (local_id);
CREATE INDEX ON dc.abrigo (orgao_id);
CREATE INDEX ON dc.operacao_abrigo (abrigo_id);
CREATE INDEX ON dc.operacao_abrigo (evento_id);
CREATE INDEX ON dc.acolhimento (operacao_abrigo_id);
CREATE INDEX ON dc.acolhimento (familia_id);
CREATE INDEX ON dc.pessoa_acolhida (acolhimento_id);
CREATE INDEX ON dc.pessoa_acolhida (pessoa_id);
CREATE INDEX ON dc.observacao_ambiental (fonte_id);
CREATE INDEX ON dc.observacao_ambiental USING gist (localizacao);
CREATE INDEX ON dc.previsao_ambiental (fonte_id);
CREATE INDEX ON dc.previsao_ambiental USING gist (localizacao);
CREATE INDEX ON dc.alerta_publico (fonte_id);
CREATE INDEX ON dc.alerta_publico (publicador_id);
CREATE INDEX ON dc.alerta_publico (substitui_id);
CREATE INDEX ON dc.alerta_area (alerta_id);
CREATE INDEX ON dc.alerta_area (area_id);
CREATE INDEX ON dc.alerta_evento (alerta_id);
CREATE INDEX ON dc.alerta_evento (evento_id);
CREATE INDEX ON dc.lote_importacao (sistema_origem_id);
CREATE INDEX ON dc.registro_externo (sistema_origem_id);
CREATE INDEX ON dc.registro_importado (registro_externo_id);
CREATE INDEX ON dc.registro_importado (lote_id);
CREATE INDEX ON dc.vinculo_importacao (registro_importado_id);
CREATE INDEX ON dc.vinculo_importacao (pessoa_id);
CREATE INDEX ON dc.vinculo_importacao (familia_id);
CREATE INDEX ON dc.vinculo_importacao (ocorrencia_id);
CREATE INDEX ON dc.vinculo_importacao (arquivo_id);
CREATE INDEX ON dc.consulta_cad_unico (sistema_origem_id);
CREATE INDEX ON dc.consulta_cad_unico (pessoa_id);
CREATE INDEX ON dc.consulta_cad_unico (familia_id);
CREATE INDEX ON dc.consulta_cad_unico (solicitante_id);
CREATE INDEX ON dc.usuario_perfil (usuario_id);
CREATE INDEX ON dc.usuario_perfil (perfil_id);
CREATE INDEX ON dc.perfil_permissao (perfil_id);
CREATE INDEX ON dc.perfil_permissao (permissao_id);
CREATE INDEX ON dc.auditoria (usuario_id);
CREATE INDEX ON dc.auditoria (sistema_origem_id);
CREATE INDEX ON dc.historico_dado (auditoria_id);

-- Temporal exclusion constraints also protect concurrent inserts.
ALTER TABLE dc.membro_familia ADD CONSTRAINT membro_familia_periodo EXCLUDE USING gist
(familia_id WITH =, pessoa_id WITH =, daterange(inicio,fim,'[)') WITH &&);
ALTER TABLE dc.membro_equipe ADD CONSTRAINT membro_equipe_periodo EXCLUDE USING gist
(equipe_id WITH =, usuario_id WITH =, tstzrange(inicio,fim,'[)') WITH &&);
ALTER TABLE dc.pessoa_acolhida ADD CONSTRAINT pessoa_acolhida_periodo EXCLUDE USING gist
(pessoa_id WITH =, tstzrange(entrada_em,saida_em,'[)') WITH &&);
CREATE UNIQUE INDEX operacao_aberta_por_abrigo ON dc.operacao_abrigo(abrigo_id) WHERE fim IS NULL;
CREATE UNIQUE INDEX vinculo_importacao_pessoa ON dc.vinculo_importacao(registro_importado_id,pessoa_id) WHERE pessoa_id IS NOT NULL;
CREATE UNIQUE INDEX vinculo_importacao_familia ON dc.vinculo_importacao(registro_importado_id,familia_id) WHERE familia_id IS NOT NULL;
CREATE UNIQUE INDEX vinculo_importacao_ocorrencia ON dc.vinculo_importacao(registro_importado_id,ocorrencia_id) WHERE ocorrencia_id IS NOT NULL;
CREATE UNIQUE INDEX vinculo_importacao_arquivo ON dc.vinculo_importacao(registro_importado_id,arquivo_id) WHERE arquivo_id IS NOT NULL;
CREATE INDEX ON dc.ocorrencia(situacao,recebido_em);
CREATE INDEX ON dc.protocolo(situacao,aberto_em);
CREATE INDEX ON dc.registro_importado(situacao,recebido_em);
CREATE INDEX ON dc.movimentacao_estoque(efetivada_em);
