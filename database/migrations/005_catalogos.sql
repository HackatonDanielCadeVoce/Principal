INSERT INTO dc.tipo_ocorrencia(codigo,nome) VALUES
('enchente','Enchente'),('inundacao','Inundação'),('ciclone','Ciclone'),
('tempestade','Tempestade'),('vendaval','Vendaval'),('granizo','Granizo'),
('incendio','Incêndio'),('risco_desabamento','Risco de desabamento'),
('arvore_em_risco','Árvore em risco'),('queda_arvore','Queda de árvore'),
('moradia_irregular','Moradia em área irregular'),('outro','Outro');

INSERT INTO dc.condicao_vulnerabilidade(codigo,nome) VALUES
('deficiencia','Pessoa com deficiência'),('mobilidade_reduzida','Mobilidade reduzida'),
('gestante','Gestante'),('dependencia_cuidados','Dependência de cuidados');

INSERT INTO dc.perfil_acesso(codigo,nome) VALUES
('administrador_acesso','Administrador de acesso'),('coordenacao','Coordenação'),
('atendimento','Atendimento'),('equipe_tecnica','Equipe técnica'),('logistica','Logística');

INSERT INTO dc.permissao(codigo,descricao) VALUES
('acesso.gerenciar','Gerenciar usuários e perfis'),
('ocorrencia.ler','Consultar ocorrências no âmbito autorizado'),
('ocorrencia.escrever','Cadastrar e atualizar ocorrências no âmbito autorizado'),
('protocolo.gerenciar','Coordenar protocolos e encaminhamentos'),
('vistoria.gerenciar','Registrar vistorias'),('documento.emitir','Emitir documentos'),
('estoque.gerenciar','Movimentar materiais'),('entrega.gerenciar','Registrar entregas'),
('abrigo.gerenciar','Gerenciar abrigos e acolhimentos'),('alerta.publicar','Publicar alertas'),
('pessoa.documento.ler','Consultar documentos pessoais'),('pessoa.contato.ler','Consultar contatos'),
('vulnerabilidade.ler','Consultar vulnerabilidades'),('arquivo.privado.ler','Consultar anexos privados'),
('cadunico.consultar','Consultar respostas cadastrais autorizadas'),
('auditoria.ler','Consultar auditoria e histórico restrito'),
('ambito.transversal','Acessar processos de outros órgãos');

INSERT INTO dc.perfil_permissao(perfil_id,permissao_id)
SELECT p.id,m.id FROM dc.perfil_acesso p JOIN dc.permissao m ON
    (p.codigo='administrador_acesso' AND m.codigo='acesso.gerenciar') OR
    (p.codigo='coordenacao' AND m.codigo IN ('ocorrencia.ler','protocolo.gerenciar',
        'abrigo.gerenciar','alerta.publicar')) OR
    (p.codigo='atendimento' AND m.codigo IN ('ocorrencia.ler','ocorrencia.escrever')) OR
    (p.codigo='equipe_tecnica' AND m.codigo IN ('ocorrencia.ler','vistoria.gerenciar','documento.emitir')) OR
    (p.codigo='logistica' AND m.codigo IN ('estoque.gerenciar','entrega.gerenciar'));

-- No accounts, CPF, external credentials or assumed CadÚnico contract are seeded.
