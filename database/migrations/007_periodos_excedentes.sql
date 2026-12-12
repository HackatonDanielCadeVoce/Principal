ALTER TABLE dc.residencia_familia ADD CONSTRAINT residencia_familia_periodo EXCLUDE USING gist
(familia_id WITH =, imovel_id WITH =, daterange(inicio,fim,'[)') WITH &&);

CREATE FUNCTION dc.justificar_excedente_abrigo() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
DECLARE operacao uuid;
BEGIN
    IF TG_TABLE_NAME='pessoa_acolhida' THEN
        SELECT operacao_abrigo_id INTO operacao FROM dc.acolhimento
        WHERE id=CASE WHEN TG_OP='DELETE' THEN OLD.acolhimento_id ELSE NEW.acolhimento_id END;
    ELSIF TG_TABLE_NAME='acolhimento' THEN
        operacao:=CASE WHEN TG_OP='DELETE' THEN OLD.operacao_abrigo_id ELSE NEW.operacao_abrigo_id END;
    ELSE
        operacao:=NEW.id;
    END IF;
    -- Capacity can be exceeded to reflect reality, but requires an audited reason.
    -- Test all admission instants, including historical occupancy, not only NOW().
    IF nullif(btrim(current_setting('app.motivo',true)),'') IS NULL AND EXISTS(
      SELECT 1 FROM dc.operacao_abrigo o JOIN dc.acolhimento a ON a.operacao_abrigo_id=o.id
      JOIN dc.pessoa_acolhida inicio ON inicio.acolhimento_id=a.id
      WHERE o.id=operacao AND (
        SELECT count(*) FROM dc.pessoa_acolhida p JOIN dc.acolhimento grupo ON grupo.id=p.acolhimento_id
        WHERE grupo.operacao_abrigo_id=o.id AND p.entrada_em<=inicio.entrada_em
          AND (p.saida_em IS NULL OR p.saida_em>inicio.entrada_em))>o.capacidade_operacional) THEN
        RAISE EXCEPTION 'Excedente de abrigo exige app.motivo';
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER justificar_pessoa_acolhida AFTER INSERT OR UPDATE OR DELETE ON dc.pessoa_acolhida
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.justificar_excedente_abrigo();
CREATE CONSTRAINT TRIGGER justificar_acolhimento AFTER INSERT OR UPDATE OR DELETE ON dc.acolhimento
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.justificar_excedente_abrigo();
CREATE CONSTRAINT TRIGGER justificar_capacidade AFTER INSERT OR UPDATE ON dc.operacao_abrigo
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.justificar_excedente_abrigo();
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA dc FROM PUBLIC;
