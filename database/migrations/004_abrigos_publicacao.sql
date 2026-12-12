CREATE FUNCTION dc.validar_abrigos_alertas() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF EXISTS(SELECT 1 FROM dc.acolhimento a JOIN dc.operacao_abrigo o ON o.id=a.operacao_abrigo_id
      WHERE a.entrada_em<o.inicio OR (o.fim IS NOT NULL AND (a.saida_em IS NULL OR a.saida_em>o.fim))
        OR NOT EXISTS(SELECT 1 FROM dc.pessoa_acolhida WHERE acolhimento_id=a.id)) THEN
        RAISE EXCEPTION 'Acolhimento deve conter pessoas e estar dentro da operação';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.pessoa_acolhida p JOIN dc.acolhimento a ON a.id=p.acolhimento_id
      WHERE p.entrada_em<a.entrada_em OR (a.saida_em IS NOT NULL AND (p.saida_em IS NULL OR p.saida_em>a.saida_em))
        OR NOT EXISTS(SELECT 1 FROM dc.membro_familia m WHERE m.pessoa_id=p.pessoa_id
          AND m.familia_id=a.familia_id AND m.inicio<=(p.entrada_em AT TIME ZONE 'America/Sao_Paulo')::date
          AND (m.fim IS NULL OR m.fim>(p.entrada_em AT TIME ZONE 'America/Sao_Paulo')::date))) THEN
        RAISE EXCEPTION 'Pessoa acolhida fora do período familiar ou sem vínculo';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.alerta_publico a WHERE a.situacao='publicado'
      AND NOT EXISTS(SELECT 1 FROM dc.alerta_area WHERE alerta_id=a.id)) THEN
        RAISE EXCEPTION 'Alerta publicado exige área';
    END IF;
    IF EXISTS(SELECT 1 FROM dc.solicitacao_laudo s WHERE s.situacao='atendida'
      AND NOT EXISTS(SELECT 1 FROM dc.documento_emitido WHERE solicitacao_laudo_id=s.id)) THEN
        RAISE EXCEPTION 'Solicitação atendida exige documento';
    END IF;
    RETURN NULL;
END $$;
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['operacao_abrigo','acolhimento','pessoa_acolhida','membro_familia',
      'alerta_publico','alerta_area','solicitacao_laudo','documento_emitido'] LOOP
        EXECUTE format('CREATE CONSTRAINT TRIGGER abrigo_alerta_consistente AFTER INSERT OR UPDATE OR DELETE ON dc.%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.validar_abrigos_alertas()',t);
    END LOOP;
END $$;

CREATE FUNCTION dc.proteger_alerta() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF OLD.situacao IN ('publicado','retirado') THEN
        IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Alerta publicado não pode ser excluído'; END IF;
        IF (to_jsonb(NEW)-'situacao'-'atualizado_em') IS DISTINCT FROM
           (to_jsonb(OLD)-'situacao'-'atualizado_em') OR NEW.situacao<>'retirado' THEN
            RAISE EXCEPTION 'Conteúdo publicado é imutável; publique substituto';
        END IF;
        IF nullif(current_setting('app.motivo',true),'') IS NULL THEN
            RAISE EXCEPTION 'Retirada exige motivo';
        END IF;
    END IF;
    RETURN CASE WHEN TG_OP='DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER b_alerta BEFORE UPDATE OR DELETE ON dc.alerta_publico
FOR EACH ROW EXECUTE FUNCTION dc.proteger_alerta();

CREATE VIEW dc.ocupacao_abrigos AS
SELECT o.id AS operacao_id,o.abrigo_id,o.capacidade_operacional,
    count(p.id) FILTER (WHERE p.entrada_em<=CURRENT_TIMESTAMP AND
        (p.saida_em IS NULL OR p.saida_em>CURRENT_TIMESTAMP)) AS ocupacao,
    greatest(0,count(p.id) FILTER (WHERE p.entrada_em<=CURRENT_TIMESTAMP AND
        (p.saida_em IS NULL OR p.saida_em>CURRENT_TIMESTAMP))-o.capacidade_operacional) AS excedente
FROM dc.operacao_abrigo o LEFT JOIN dc.acolhimento a ON a.operacao_abrigo_id=o.id
LEFT JOIN dc.pessoa_acolhida p ON p.acolhimento_id=a.id
GROUP BY o.id;

-- Public projections intentionally exclude residential locations and personal data.
CREATE VIEW publico.alertas AS
SELECT a.id,a.titulo,a.mensagem,a.severidade,a.emitido_em,a.valido_desde,a.valido_ate,
    f.nome AS fonte FROM dc.alerta_publico a JOIN dc.fonte_dados f ON f.id=a.fonte_id
WHERE a.situacao='publicado' AND a.valido_desde<=CURRENT_TIMESTAMP AND a.valido_ate>CURRENT_TIMESTAMP;
CREATE VIEW publico.areas AS
SELECT id,nome,categoria,geometria,fonte_id,valida_desde,valida_ate
FROM dc.area_geografica WHERE publicavel AND valida_desde<=CURRENT_TIMESTAMP
    AND (valida_ate IS NULL OR valida_ate>CURRENT_TIMESTAMP);
CREATE VIEW publico.alertas_areas AS
SELECT aa.alerta_id,aa.area_id FROM dc.alerta_area aa
JOIN publico.alertas a ON a.id=aa.alerta_id JOIN publico.areas g ON g.id=aa.area_id;
CREATE VIEW publico.abrigos AS
SELECT a.id,a.nome,a.contato_publico,l.logradouro,l.numero,l.bairro,l.municipio,l.uf,l.ponto,
    o.inicio,o.capacidade_operacional
FROM dc.abrigo a JOIN dc.local l ON l.id=a.local_id
JOIN dc.operacao_abrigo o ON o.abrigo_id=a.id AND o.situacao='aberta'
WHERE a.ativo;

REVOKE ALL ON ALL TABLES IN SCHEMA dc, publico FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA dc FROM PUBLIC;
ALTER DEFAULT PRIVILEGES IN SCHEMA dc REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
