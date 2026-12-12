-- Run by manage.py test inside a transaction that is rolled back.
CREATE FUNCTION pg_temp.rejeitar(comando text, mensagem text) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE rejeitado boolean := false;
BEGIN
    BEGIN
        EXECUTE comando;
        SET CONSTRAINTS ALL IMMEDIATE;
    EXCEPTION WHEN OTHERS THEN
        IF SQLSTATE<>mensagem AND position(mensagem IN SQLERRM)=0 THEN
            RAISE EXCEPTION 'Erro inesperado: %, esperado: %',SQLERRM,mensagem;
        END IF;
        rejeitado:=true;
    END;
    SET CONSTRAINTS ALL DEFERRED;
    IF NOT rejeitado THEN RAISE EXCEPTION 'Operação inválida foi aceita: %',comando; END IF;
END $$;

DO $$
#variable_conflict use_variable
DECLARE
    local_a uuid; local_b uuid; orgao uuid; usuario uuid; pessoa uuid; pessoa_b uuid;
    familia uuid; imovel uuid; evento uuid; tipo uuid; ocorrencia uuid; ocorrencia_b uuid;
    protocolo uuid; protocolo_b uuid; familia_oc uuid; tarefa uuid; equipe uuid; vistoria uuid;
    pedido uuid; documento uuid; arquivo uuid; arquivo_b uuid; deposito uuid; material uuid; movimento uuid;
    saida uuid; entrega uuid; abrigo uuid; operacao uuid; acolhimento uuid;
    fonte uuid; area uuid; alerta uuid; alerta_vencido uuid; origem uuid; lote uuid;
    externo uuid; importado uuid; contador integer;
BEGIN
    INSERT INTO dc.local(municipio,uf,referencia,origem,ponto)
      VALUES('Pelotas','RS','Local de teste','teste',ST_SetSRID(ST_Point(-52.34,-31.77),4326)) RETURNING id INTO local_a;
    INSERT INTO dc.local(municipio,uf,referencia,origem)
      VALUES('Pelotas','RS','Outro local','teste') RETURNING id INTO local_b;
    INSERT INTO dc.orgao(nome,tipo) VALUES('Órgão de teste','municipal') RETURNING id INTO orgao;
    INSERT INTO dc.usuario_interno(orgao_id,identificador_autenticacao,nome_exibicao)
      VALUES(orgao,'teste-integridade','Operador teste') RETURNING id INTO usuario;
    PERFORM set_config('app.usuario_id',usuario::text,true);
    INSERT INTO dc.pessoa(nome,cpf) VALUES('Pessoa de teste','111.222.333-44') RETURNING id INTO pessoa;
    INSERT INTO dc.pessoa(nome) VALUES('Pessoa sem CPF') RETURNING id INTO pessoa_b;
    IF (SELECT cpf FROM dc.pessoa WHERE id=pessoa)<>'11122233344' THEN RAISE EXCEPTION 'CPF não normalizado'; END IF;
    PERFORM pg_temp.rejeitar($q$INSERT INTO dc.pessoa(nome,cpf) VALUES('Duplicada','11122233344')$q$,'23505');
    INSERT INTO dc.familia(responsavel_id,cadastrada_em) VALUES(pessoa,now()) RETURNING id INTO familia;
    INSERT INTO dc.membro_familia(familia_id,pessoa_id,parentesco,inicio)
      VALUES(familia,pessoa,'responsavel','2020-01-01'),(familia,pessoa_b,'filho','2020-01-01');
    INSERT INTO dc.imovel(local_id,tipo) VALUES(local_a,'casa') RETURNING id INTO imovel;
    INSERT INTO dc.residencia_familia(familia_id,imovel_id,inicio,natureza,origem)
      VALUES(familia,imovel,'2020-01-01','declarada','teste');
    INSERT INTO dc.evento_desastre(nome,inicio,situacao) VALUES('Enchente teste',now(),'ativo') RETURNING id INTO evento;
    SELECT id INTO tipo FROM dc.tipo_ocorrencia WHERE codigo='enchente';
    INSERT INTO dc.ocorrencia(classificacao,tipo_ocorrencia_id,evento_id,local_id,imovel_id,recebido_em,descricao)
      VALUES('natural',tipo,evento,local_a,imovel,now(),'Relato teste') RETURNING id INTO ocorrencia;
    INSERT INTO dc.ocorrencia(classificacao,tipo_ocorrencia_id,local_id,recebido_em,descricao)
      VALUES('individual',tipo,local_b,now(),'Situação isolada') RETURNING id INTO ocorrencia_b;
    INSERT INTO dc.protocolo(numero,ocorrencia_id,finalidade,aberto_em,responsavel_id)
      VALUES('TESTE-001',ocorrencia,'Atendimento',now(),usuario) RETURNING id INTO protocolo;
    INSERT INTO dc.protocolo(numero,ocorrencia_id,finalidade,aberto_em)
      VALUES('TESTE-002',ocorrencia_b,'Atendimento isolado',now()) RETURNING id INTO protocolo_b;
    INSERT INTO dc.familia_ocorrencia(familia_id,ocorrencia_id,moradores_declarados,registrado_em,origem)
      VALUES(familia,ocorrencia,5,now(),'chatbot') RETURNING id INTO familia_oc;
    UPDATE dc.familia_ocorrencia SET moradores_declarados=6 WHERE id=familia_oc;
    IF NOT EXISTS(SELECT 1 FROM dc.historico_dado h JOIN dc.auditoria a ON a.id=h.auditoria_id
      WHERE a.registro_id=familia_oc AND h.campo='moradores_declarados' AND h.valor_anterior='5' AND h.valor_novo='6') THEN
        RAISE EXCEPTION 'Histórico cadastral ausente';
    END IF;
    PERFORM pg_temp.rejeitar(format('UPDATE dc.ocorrencia SET local_id=%L WHERE id=%L',local_b,ocorrencia),'Imóvel e local');
    INSERT INTO dc.tarefa_atendimento(protocolo_id,descricao) VALUES(protocolo,'Agendar vistoria') RETURNING id INTO tarefa;
    PERFORM pg_temp.rejeitar(format('UPDATE dc.protocolo SET situacao=''encerrado'',encerrado_em=now(),motivo_encerramento=''teste'' WHERE id=%L',protocolo),'ações pendentes');
    UPDATE dc.tarefa_atendimento SET situacao='concluida',concluida_em=now(),resultado='Concluído' WHERE id=tarefa;
    UPDATE dc.protocolo SET situacao='encerrado',encerrado_em=now(),motivo_encerramento='Teste concluído' WHERE id=protocolo;
    IF (SELECT count(*) FROM dc.historico_protocolo WHERE protocolo_id=protocolo)<>2 THEN RAISE EXCEPTION 'Histórico protocolo'; END IF;
    PERFORM set_config('app.motivo','Reabrir para teste',true);
    UPDATE dc.protocolo SET situacao='em_execucao',encerrado_em=NULL WHERE id=protocolo;

    INSERT INTO dc.equipe(orgao_id,nome) VALUES(orgao,'Equipe técnica teste') RETURNING id INTO equipe;
    INSERT INTO dc.vistoria(protocolo_id,imovel_id,equipe_id,situacao,realizada_em,conclusoes,recomendacoes)
      VALUES(protocolo,imovel,equipe,'realizada',now(),'Cobertura danificada','Reparar cobertura') RETURNING id INTO vistoria;
    INSERT INTO dc.solicitacao_laudo(protocolo_id,solicitante_id,imovel_id,finalidade,solicitada_em,situacao)
      VALUES(protocolo,pessoa,imovel,'Programa habitacional',now(),'deferida') RETURNING id INTO pedido;
    INSERT INTO dc.arquivo(chave_armazenamento,nome_original,mime_type,tamanho_bytes,hash_conteudo,recebido_em,origem,situacao)
      VALUES('teste/laudo.pdf','laudo.pdf','application/pdf',100,repeat('a',64),now(),'teste','disponivel') RETURNING id INTO arquivo;
    INSERT INTO dc.documento_emitido(protocolo_id,vistoria_id,solicitacao_laudo_id,tipo,numero,versao,emitido_em,emissor_id,arquivo_id)
      VALUES(protocolo,vistoria,pedido,'laudo','LAUDO-TESTE',1,now(),usuario,arquivo) RETURNING id INTO documento;
    IF (SELECT situacao FROM dc.solicitacao_laudo WHERE id=pedido)<>'atendida' THEN RAISE EXCEPTION 'Laudo não atende solicitação'; END IF;
    PERFORM pg_temp.rejeitar(format('UPDATE dc.documento_emitido SET numero=''ALTERADO'' WHERE id=%L',documento),'imutável');
    INSERT INTO dc.arquivo(chave_armazenamento,nome_original,mime_type,tamanho_bytes,hash_conteudo,recebido_em,origem,situacao)
      VALUES('teste/laudo-v2.pdf','laudo-v2.pdf','application/pdf',110,repeat('c',64),now(),'teste','disponivel') RETURNING id INTO arquivo_b;
    INSERT INTO dc.documento_emitido(protocolo_id,vistoria_id,solicitacao_laudo_id,tipo,numero,versao,emitido_em,emissor_id,arquivo_id,substitui_id)
      VALUES(protocolo,vistoria,pedido,'laudo','LAUDO-TESTE',2,now(),usuario,arquivo_b,documento);
    IF (SELECT count(*) FROM dc.documento_emitido WHERE numero='LAUDO-TESTE')<>2 THEN RAISE EXCEPTION 'Retificação apagou original'; END IF;

    INSERT INTO dc.deposito(nome,local_id,orgao_id) VALUES('Depósito teste',local_a,orgao) RETURNING id INTO deposito;
    INSERT INTO dc.material(codigo,nome,unidade,fracionavel) VALUES('TELHA-TESTE','Telha','un',false) RETURNING id INTO material;
    INSERT INTO dc.movimentacao_estoque(tipo,destino_deposito_id,responsavel_id,efetivada_em,motivo)
      VALUES('entrada',deposito,usuario,now(),'Doação de teste') RETURNING id INTO movimento;
    INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade) VALUES(movimento,material,10);
    SET CONSTRAINTS ALL IMMEDIATE;
    SET CONSTRAINTS ALL DEFERRED;
    PERFORM pg_temp.rejeitar(format($q$WITH m AS (
      INSERT INTO dc.movimentacao_estoque(tipo,origem_deposito_id,responsavel_id,efetivada_em,motivo)
      VALUES('saida',%L,%L,now(),'Excesso') RETURNING id)
      INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade) SELECT id,%L,11 FROM m$q$,deposito,usuario,material),'Saldo');
    PERFORM pg_temp.rejeitar(format($q$WITH m AS (
      INSERT INTO dc.movimentacao_estoque(tipo,destino_deposito_id,responsavel_id,efetivada_em,motivo)
      VALUES('entrada',%L,%L,now(),'Fracionado') RETURNING id)
      INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade) SELECT id,%L,0.5 FROM m$q$,deposito,usuario,material),'fracionada');
    INSERT INTO dc.pessoa_ocorrencia(pessoa_id,ocorrencia_id,papel,registrado_em,origem)
      VALUES(pessoa,ocorrencia,'recebedor',now(),'teste');
    INSERT INTO dc.movimentacao_estoque(tipo,origem_deposito_id,responsavel_id,efetivada_em,motivo)
      VALUES('saida',deposito,usuario,now(),'Entrega parcial') RETURNING id INTO saida;
    INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade) VALUES(saida,material,6);
    INSERT INTO dc.entrega(protocolo_id,familia_ocorrencia_id,situacao,realizada_em,responsavel_id,recebedor_id,comprovante_id,movimentacao_saida_id)
      VALUES(protocolo,familia_oc,'realizada',now(),usuario,pessoa,arquivo,saida) RETURNING id INTO entrega;
    INSERT INTO dc.item_entrega(entrega_id,material_id,quantidade_planejada,quantidade_entregue) VALUES(entrega,material,10,6);
    SET CONSTRAINTS ALL IMMEDIATE;
    SET CONSTRAINTS ALL DEFERRED;
    INSERT INTO dc.movimentacao_estoque(tipo,destino_deposito_id,responsavel_id,efetivada_em,motivo,entrega_devolucao_id)
      VALUES('devolucao',deposito,usuario,now(),'Devolução parcial',entrega) RETURNING id INTO movimento;
    INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade) VALUES(movimento,material,2);
    SET CONSTRAINTS ALL IMMEDIATE;
    SET CONSTRAINTS ALL DEFERRED;
    IF (SELECT saldo FROM dc.saldo_estoque WHERE deposito_id=deposito AND material_id=material)<>6 THEN RAISE EXCEPTION 'Saldo incorreto'; END IF;
    PERFORM pg_temp.rejeitar(format($q$WITH m AS (
      INSERT INTO dc.movimentacao_estoque(tipo,destino_deposito_id,responsavel_id,efetivada_em,motivo,entrega_devolucao_id)
      VALUES('devolucao',%L,%L,now(),'Excesso',%L) RETURNING id)
      INSERT INTO dc.item_movimentacao(movimentacao_id,material_id,quantidade) SELECT id,%L,5 FROM m$q$,deposito,usuario,entrega,material),'Devolução excede');
    PERFORM pg_temp.rejeitar(format('INSERT INTO dc.entrega(protocolo_id,familia_ocorrencia_id) VALUES(%L,%L)',protocolo_b,familia_oc),'ocorrências diferentes');

    INSERT INTO dc.abrigo(nome,local_id,orgao_id,capacidade_cadastrada) VALUES('Abrigo teste',local_b,orgao,1) RETURNING id INTO abrigo;
    INSERT INTO dc.operacao_abrigo(abrigo_id,inicio,capacidade_operacional) VALUES(abrigo,now()-interval '2 days',1) RETURNING id INTO operacao;
    INSERT INTO dc.acolhimento(operacao_abrigo_id,familia_id,entrada_em) VALUES(operacao,familia,now()-interval '1 day') RETURNING id INTO acolhimento;
    INSERT INTO dc.pessoa_acolhida(acolhimento_id,pessoa_id,entrada_em)
      VALUES(acolhimento,pessoa,now()-interval '1 day');
    PERFORM set_config('app.motivo','',true);
    PERFORM pg_temp.rejeitar(format('INSERT INTO dc.pessoa_acolhida(acolhimento_id,pessoa_id,entrada_em) VALUES(%L,%L,now()-interval ''1 hour'')',acolhimento,pessoa_b),'Excedente de abrigo');
    PERFORM set_config('app.motivo','Acolhimento emergencial acima da capacidade',true);
    INSERT INTO dc.pessoa_acolhida(acolhimento_id,pessoa_id,entrada_em)
      VALUES(acolhimento,pessoa_b,now()-interval '1 hour');
    SET CONSTRAINTS ALL IMMEDIATE;
    SET CONSTRAINTS ALL DEFERRED;
    IF (SELECT ocupacao FROM dc.ocupacao_abrigos WHERE operacao_id=operacao)<>2 THEN RAISE EXCEPTION 'Ocupação'; END IF;
    IF (SELECT excedente FROM dc.ocupacao_abrigos WHERE operacao_id=operacao)<>1 THEN RAISE EXCEPTION 'Excedente'; END IF;
    PERFORM pg_temp.rejeitar(format('INSERT INTO dc.pessoa_acolhida(acolhimento_id,pessoa_id,entrada_em) VALUES(%L,%L,now())',acolhimento,pessoa),'23P01');
    PERFORM pg_temp.rejeitar(format('UPDATE dc.operacao_abrigo SET situacao=''encerrada'',fim=now() WHERE id=%L',operacao),'dentro da operação');

    INSERT INTO dc.fonte_dados(nome) VALUES('Fonte teste') RETURNING id INTO fonte;
    INSERT INTO dc.area_geografica(nome,categoria,geometria,fonte_id,emitida_em,valida_desde,publicavel)
      VALUES('Área teste','risco_enchente',ST_SetSRID(ST_Point(-52.34,-31.77),4326),fonte,now(),now()-interval '1 hour',true) RETURNING id INTO area;
    INSERT INTO dc.alerta_publico(fonte_id,titulo,mensagem,severidade,situacao,emitido_em,valido_desde,valido_ate,publicado_em,publicador_id)
      VALUES(fonte,'Alerta teste','Mensagem pública','alerta','publicado',now(),now()-interval '1 hour',now()+interval '1 day',now(),usuario) RETURNING id INTO alerta;
    INSERT INTO dc.alerta_area(alerta_id,area_id) VALUES(alerta,area);
    INSERT INTO dc.alerta_publico(fonte_id,titulo,mensagem,severidade,situacao,emitido_em,valido_desde,valido_ate,publicado_em,publicador_id)
      VALUES(fonte,'Alerta vencido','Histórico','atencao','publicado',now()-interval '3 days',now()-interval '2 days',now()-interval '1 day',now()-interval '3 days',usuario) RETURNING id INTO alerta_vencido;
    INSERT INTO dc.alerta_area(alerta_id,area_id) VALUES(alerta_vencido,area);
    IF NOT EXISTS(SELECT 1 FROM publico.alertas WHERE id=alerta) OR EXISTS(SELECT 1 FROM publico.alertas WHERE id=alerta_vencido) THEN RAISE EXCEPTION 'Filtro de validade'; END IF;
    IF EXISTS(SELECT 1 FROM information_schema.columns WHERE table_schema='publico' AND column_name IN ('cpf','telefone','familia_id','pessoa_id','contato')) THEN RAISE EXCEPTION 'Dados pessoais na projeção pública'; END IF;

    INSERT INTO dc.sistema_origem(codigo,nome) VALUES('teste_integracao','Integração teste') RETURNING id INTO origem;
    INSERT INTO dc.lote_importacao(sistema_origem_id,chave_lote,recebido_em) VALUES(origem,'lote-1',now()) RETURNING id INTO lote;
    INSERT INTO dc.registro_externo(sistema_origem_id,tipo_objeto,chave_externa) VALUES(origem,'relato','relato-1') RETURNING id INTO externo;
    INSERT INTO dc.registro_importado(registro_externo_id,lote_id,versao_origem,hash_conteudo,referencia_payload,recebido_em)
      VALUES(externo,lote,'1',repeat('b',64),'privado/payload-1',now()) RETURNING id INTO importado;
    PERFORM pg_temp.rejeitar(format($q$INSERT INTO dc.registro_importado(registro_externo_id,lote_id,versao_origem,hash_conteudo,referencia_payload,recebido_em)
      VALUES(%L,%L,'1',repeat('b',64),'privado/payload-1',now())$q$,externo,lote),'23505');
    INSERT INTO dc.vinculo_importacao(registro_importado_id,ocorrencia_id,acao,aplicado_em) VALUES(importado,ocorrencia,'vinculado',now());
    INSERT INTO dc.consulta_cad_unico(sistema_origem_id,familia_id,solicitada_em,respondida_em,resultado)
      VALUES(origem,familia,now(),now(),'indisponivel'),(origem,familia,now(),now(),'nao_localizado');
    IF (SELECT count(DISTINCT resultado) FROM dc.consulta_cad_unico WHERE familia_id=familia)<>2 THEN RAISE EXCEPTION 'Consulta falha e não localização confundidas'; END IF;
    PERFORM pg_temp.rejeitar(format('DELETE FROM dc.familia WHERE id=%L',familia),'23001');
    SET CONSTRAINTS ALL IMMEDIATE;
    RAISE NOTICE 'Integridade, histórico, estoque, abrigos, publicação e importação: OK';
END $$;
