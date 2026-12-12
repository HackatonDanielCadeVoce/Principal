-- One transaction lock deliberately serializes stock writes in this initial version.
-- It favors correctness over throughput; split locks by deposit/material only after load tests.
ALTER TABLE dc.movimentacao_estoque ADD COLUMN transacao_registro bigint NOT NULL DEFAULT txid_current();
ALTER TABLE dc.entrega ADD COLUMN transacao_realizacao bigint;

CREATE VIEW dc.saldo_estoque AS
SELECT deposito_id, material_id, sum(quantidade) AS saldo
FROM (
    SELECT m.destino_deposito_id AS deposito_id,i.material_id,i.quantidade
    FROM dc.movimentacao_estoque m JOIN dc.item_movimentacao i ON i.movimentacao_id=m.id
    WHERE m.destino_deposito_id IS NOT NULL
    UNION ALL
    SELECT m.origem_deposito_id,i.material_id,-i.quantidade
    FROM dc.movimentacao_estoque m JOIN dc.item_movimentacao i ON i.movimentacao_id=m.id
    WHERE m.origem_deposito_id IS NOT NULL
) itens GROUP BY deposito_id,material_id;

CREATE FUNCTION dc.travar_estoque() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
DECLARE m uuid; e uuid; x bigint; estado text;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'Operações de estoque exigem isolamento READ COMMITTED';
    END IF;
    PERFORM pg_advisory_xact_lock(742901,2);
    IF TG_TABLE_NAME IN ('movimentacao_estoque','item_movimentacao') THEN
        IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Movimentos e itens são imutáveis'; END IF;
        IF TG_TABLE_NAME='movimentacao_estoque' THEN
            NEW.transacao_registro:=txid_current();
            IF EXISTS(SELECT 1 FROM dc.deposito WHERE id IN (NEW.origem_deposito_id,NEW.destino_deposito_id) AND NOT ativo) THEN
                RAISE EXCEPTION 'Depósito inativo';
            END IF;
        ELSE
            SELECT transacao_registro INTO x FROM dc.movimentacao_estoque WHERE id=NEW.movimentacao_id;
            IF x IS DISTINCT FROM txid_current() THEN
                RAISE EXCEPTION 'Itens devem ser inseridos na transação do movimento';
            END IF;
        END IF;
    ELSIF TG_TABLE_NAME='entrega' THEN
        IF TG_OP<>'INSERT' AND OLD.situacao='realizada' THEN
            RAISE EXCEPTION 'Entrega realizada é imutável; registre devolução';
        END IF;
        IF TG_OP='DELETE' THEN RETURN OLD; END IF;
        IF NEW.situacao='realizada' THEN NEW.transacao_realizacao:=txid_current();
        ELSE NEW.transacao_realizacao:=NULL; END IF;
    ELSIF TG_TABLE_NAME='item_entrega' THEN
        e:=CASE WHEN TG_OP='DELETE' THEN OLD.entrega_id ELSE NEW.entrega_id END;
        SELECT situacao,transacao_realizacao INTO estado,x FROM dc.entrega WHERE id=e;
        IF estado='realizada' AND x IS DISTINCT FROM txid_current() THEN
            RAISE EXCEPTION 'Itens de entrega realizada são imutáveis';
        END IF;
        IF TG_OP='UPDATE' AND NEW.entrega_id<>OLD.entrega_id THEN
            RAISE EXCEPTION 'Não mova itens entre entregas';
        END IF;
    END IF;
    RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END $$;
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['movimentacao_estoque','item_movimentacao','entrega','item_entrega'] LOOP
        EXECUTE format('CREATE TRIGGER b_estoque BEFORE INSERT OR UPDATE OR DELETE ON dc.%I FOR EACH ROW EXECUTE FUNCTION dc.travar_estoque()',t);
    END LOOP;
END $$;

CREATE FUNCTION dc.validar_estoque_entregas() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF EXISTS(SELECT 1 FROM dc.movimentacao_estoque m
      WHERE NOT EXISTS(SELECT 1 FROM dc.item_movimentacao WHERE movimentacao_id=m.id)) THEN
        RAISE EXCEPTION 'Movimentação sem itens';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.saldo_estoque WHERE saldo<0) THEN
        RAISE EXCEPTION 'Saldo de estoque insuficiente';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.item_movimentacao i JOIN dc.material m ON m.id=i.material_id
      WHERE NOT m.fracionavel AND i.quantidade<>trunc(i.quantidade)) OR
      EXISTS(SELECT 1 FROM dc.item_entrega i JOIN dc.material m ON m.id=i.material_id
      WHERE NOT m.fracionavel AND (i.quantidade_planejada<>trunc(i.quantidade_planejada)
      OR i.quantidade_entregue<>trunc(i.quantidade_entregue))) THEN
        RAISE EXCEPTION 'Material não permite quantidade fracionada';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.entrega e JOIN dc.protocolo p ON p.id=e.protocolo_id
      JOIN dc.familia_ocorrencia f ON f.id=e.familia_ocorrencia_id
      WHERE p.ocorrencia_id<>f.ocorrencia_id) THEN
        RAISE EXCEPTION 'Entrega e família pertencem a ocorrências diferentes';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.entrega e WHERE e.situacao='realizada' AND (
      NOT EXISTS(SELECT 1 FROM dc.arquivo WHERE id=e.comprovante_id AND situacao='disponivel')
      OR NOT EXISTS(SELECT 1 FROM dc.usuario_interno WHERE id=e.responsavel_id AND ativo)
      OR NOT EXISTS(SELECT 1 FROM dc.item_entrega WHERE entrega_id=e.id AND quantidade_entregue>0)
      OR NOT EXISTS(SELECT 1 FROM dc.movimentacao_estoque WHERE id=e.movimentacao_saida_id AND tipo='saida')
      OR EXISTS(
        SELECT 1 FROM
          (SELECT material_id,quantidade_entregue FROM dc.item_entrega WHERE entrega_id=e.id AND quantidade_entregue>0) a
        FULL JOIN
          (SELECT material_id,quantidade FROM dc.item_movimentacao WHERE movimentacao_id=e.movimentacao_saida_id) b
        USING(material_id) WHERE a.quantidade_entregue IS DISTINCT FROM b.quantidade))) THEN
        RAISE EXCEPTION 'Entrega realizada exige saída e itens correspondentes, responsável e comprovante disponíveis';
    END IF;
    IF EXISTS(
      SELECT 1 FROM dc.movimentacao_estoque m JOIN dc.item_movimentacao i ON i.movimentacao_id=m.id
      LEFT JOIN dc.item_entrega e ON e.entrega_id=m.entrega_devolucao_id AND e.material_id=i.material_id
      LEFT JOIN dc.entrega entrega ON entrega.id=m.entrega_devolucao_id
      WHERE m.tipo='devolucao' GROUP BY m.entrega_devolucao_id,i.material_id,e.quantidade_entregue,entrega.situacao
      HAVING e.quantidade_entregue IS NULL OR entrega.situacao<>'realizada' OR sum(i.quantidade)>e.quantidade_entregue) THEN
        RAISE EXCEPTION 'Devolução excede o entregue ou não corresponde à entrega';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.entrega e JOIN dc.protocolo p ON p.id=e.protocolo_id
      WHERE e.situacao='realizada' AND NOT EXISTS(SELECT 1 FROM dc.pessoa_ocorrencia
        WHERE pessoa_id=e.recebedor_id AND ocorrencia_id=p.ocorrencia_id AND papel='recebedor')) THEN
        RAISE EXCEPTION 'Registre o recebedor na ocorrência';
    END IF;
    RETURN NULL;
END $$;
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['movimentacao_estoque','item_movimentacao','entrega','item_entrega'] LOOP
        EXECUTE format('CREATE CONSTRAINT TRIGGER estoque_consistente AFTER INSERT OR UPDATE OR DELETE ON dc.%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.validar_estoque_entregas()',t);
    END LOOP;
END $$;
