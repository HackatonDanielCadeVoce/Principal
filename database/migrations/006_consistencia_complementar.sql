CREATE FUNCTION dc.validar_consistencia_final() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    -- Revalidate references even when the parent (not the child) was edited.
    IF EXISTS(SELECT 1 FROM dc.ocorrencia o JOIN dc.imovel i ON i.id=o.imovel_id
      WHERE i.local_id<>o.local_id) THEN RAISE EXCEPTION 'Imóvel e local da ocorrência incompatíveis'; END IF;
    IF EXISTS(SELECT 1 FROM dc.tarefa_atendimento t JOIN dc.encaminhamento e ON e.id=t.encaminhamento_id
      WHERE t.protocolo_id<>e.protocolo_id) THEN RAISE EXCEPTION 'Encaminhamento de outro protocolo'; END IF;
    IF EXISTS(SELECT 1 FROM dc.protocolo p WHERE p.situacao IN ('encerrado','cancelado') AND (
      EXISTS(SELECT 1 FROM dc.tarefa_atendimento WHERE protocolo_id=p.id AND situacao NOT IN ('concluida','cancelada'))
      OR EXISTS(SELECT 1 FROM dc.encaminhamento WHERE protocolo_id=p.id AND situacao NOT IN ('concluido','cancelado')))) THEN
        RAISE EXCEPTION 'Protocolo possui ações pendentes';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.vistoria v JOIN dc.protocolo p ON p.id=v.protocolo_id
      WHERE NOT EXISTS(SELECT 1 FROM dc.ocorrencia WHERE id=p.ocorrencia_id AND imovel_id=v.imovel_id)
        AND NOT EXISTS(SELECT 1 FROM dc.dano WHERE ocorrencia_id=p.ocorrencia_id AND imovel_id=v.imovel_id)) OR
      EXISTS(SELECT 1 FROM dc.solicitacao_laudo s JOIN dc.protocolo p ON p.id=s.protocolo_id
      WHERE NOT EXISTS(SELECT 1 FROM dc.ocorrencia WHERE id=p.ocorrencia_id AND imovel_id=s.imovel_id)
        AND NOT EXISTS(SELECT 1 FROM dc.dano WHERE ocorrencia_id=p.ocorrencia_id AND imovel_id=s.imovel_id)) THEN
        RAISE EXCEPTION 'Imóvel não vinculado à ocorrência';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.documento_emitido d JOIN dc.vistoria v ON v.id=d.vistoria_id
      WHERE d.protocolo_id<>v.protocolo_id OR v.situacao<>'realizada') OR
      EXISTS(SELECT 1 FROM dc.documento_emitido d JOIN dc.solicitacao_laudo s ON s.id=d.solicitacao_laudo_id
      LEFT JOIN dc.vistoria v ON v.id=d.vistoria_id
      WHERE d.protocolo_id<>s.protocolo_id OR s.situacao<>'atendida' OR (v.id IS NOT NULL AND v.imovel_id<>s.imovel_id)) THEN
        RAISE EXCEPTION 'Documento e fundamentos incompatíveis';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.registro_importado r JOIN dc.registro_externo e ON e.id=r.registro_externo_id
      JOIN dc.lote_importacao l ON l.id=r.lote_id WHERE e.sistema_origem_id<>l.sistema_origem_id) THEN
        RAISE EXCEPTION 'Origens de lote e registro divergem';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.lote_importacao l WHERE l.situacao='concluido' AND
      (l.concluido_em IS NULL OR EXISTS(SELECT 1 FROM dc.registro_importado r
        WHERE r.lote_id=l.id AND r.situacao<>'processado'))) THEN
        RAISE EXCEPTION 'Lote concluído deve ter todos os registros processados';
    END IF;
    RETURN NULL;
END $$;
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['ocorrencia','imovel','protocolo','dano','vistoria','solicitacao_laudo',
      'documento_emitido','tarefa_atendimento','encaminhamento','lote_importacao','registro_importado'] LOOP
        EXECUTE format('CREATE CONSTRAINT TRIGGER consistencia_final AFTER INSERT OR UPDATE OR DELETE ON dc.%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.validar_consistencia_final()',t);
    END LOOP;
END $$;

ALTER TABLE dc.alerta_publico ADD COLUMN transacao_publicacao bigint;
CREATE FUNCTION dc.marcar_publicacao() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='INSERT' THEN
        NEW.transacao_publicacao:=CASE WHEN NEW.situacao='publicado' THEN txid_current() END;
    ELSIF OLD.situacao='rascunho' AND NEW.situacao='publicado' THEN
        NEW.transacao_publicacao:=txid_current();
    ELSE
        NEW.transacao_publicacao:=OLD.transacao_publicacao;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER c_publicacao BEFORE INSERT OR UPDATE ON dc.alerta_publico
FOR EACH ROW EXECUTE FUNCTION dc.marcar_publicacao();

CREATE FUNCTION dc.proteger_referencias_historicas() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF TG_TABLE_NAME='imovel' THEN
        IF NEW.local_id<>OLD.local_id AND
          (EXISTS(SELECT 1 FROM dc.ocorrencia WHERE imovel_id=OLD.id)
          OR EXISTS(SELECT 1 FROM dc.residencia_familia WHERE imovel_id=OLD.id)
          OR EXISTS(SELECT 1 FROM dc.dano WHERE imovel_id=OLD.id)) THEN
            RAISE EXCEPTION 'Local de imóvel histórico é imutável; crie novo vínculo';
        END IF;
    ELSIF TG_TABLE_NAME IN ('alerta_area','alerta_evento') THEN
        -- Relations can be inserted only while publishing in the same transaction,
        -- or while the alert is still a draft.
        IF TG_OP='INSERT' THEN
            IF EXISTS(SELECT 1 FROM dc.alerta_publico WHERE id=NEW.alerta_id
              AND situacao<>'rascunho' AND transacao_publicacao IS DISTINCT FROM txid_current()) THEN
                RAISE EXCEPTION 'Abrangência de alerta publicado é imutável';
            END IF;
        ELSE
            IF EXISTS(SELECT 1 FROM dc.alerta_publico WHERE id=OLD.alerta_id AND situacao<>'rascunho') THEN
                RAISE EXCEPTION 'Abrangência de alerta publicado é imutável';
            END IF;
            IF TG_OP='UPDATE' AND NEW.alerta_id<>OLD.alerta_id THEN
                RAISE EXCEPTION 'Não mova vínculos entre alertas';
            END IF;
        END IF;
    ELSIF TG_TABLE_NAME='movimentacao_estoque' AND NEW.compensa_id IS NOT NULL THEN
        IF NEW.tipo NOT IN ('ajuste_entrada','ajuste_saida') OR NEW.compensa_id=NEW.id
          OR EXISTS(SELECT 1 FROM dc.entrega WHERE movimentacao_saida_id=NEW.compensa_id)
          OR EXISTS(SELECT 1 FROM dc.movimentacao_estoque WHERE id=NEW.compensa_id AND tipo='devolucao') THEN
            RAISE EXCEPTION 'Compensação inválida; materiais entregues retornam por devolução';
        END IF;
    END IF;
    RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER b_local_historico BEFORE UPDATE ON dc.imovel FOR EACH ROW EXECUTE FUNCTION dc.proteger_referencias_historicas();
CREATE TRIGGER b_area_alerta BEFORE INSERT OR UPDATE OR DELETE ON dc.alerta_area FOR EACH ROW EXECUTE FUNCTION dc.proteger_referencias_historicas();
CREATE TRIGGER b_evento_alerta BEFORE INSERT OR UPDATE OR DELETE ON dc.alerta_evento FOR EACH ROW EXECUTE FUNCTION dc.proteger_referencias_historicas();
CREATE TRIGGER c_compensacao BEFORE INSERT ON dc.movimentacao_estoque FOR EACH ROW EXECUTE FUNCTION dc.proteger_referencias_historicas();
CREATE TRIGGER b_preservar_importacao BEFORE DELETE ON dc.registro_importado FOR EACH ROW EXECUTE FUNCTION dc.bloquear_alteracao();
CREATE TRIGGER b_preservar_consulta BEFORE DELETE ON dc.consulta_cad_unico FOR EACH ROW EXECUTE FUNCTION dc.bloquear_alteracao();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA dc FROM PUBLIC;
