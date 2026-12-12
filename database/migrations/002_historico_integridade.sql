-- Actor context is set by the trusted backend with SET LOCAL / set_config(...,true).
CREATE FUNCTION dc.preparar_registro() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.id <> OLD.id OR NEW.criado_em <> OLD.criado_em THEN
            RAISE EXCEPTION 'Identificador e criação são imutáveis';
        END IF;
        NEW.atualizado_em := clock_timestamp();
    END IF;
    IF TG_TABLE_NAME = 'pessoa' THEN
      IF NEW.cpf IS NOT NULL THEN
        NEW.cpf := regexp_replace(NEW.cpf, '[.\s-]', '', 'g');
      END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION dc.auditar() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, dc, public AS $$
DECLARE
    a uuid;
    anterior jsonb := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) ELSE '{}'::jsonb END;
    novo jsonb := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) ELSE '{}'::jsonb END;
    campos text;
    item record;
BEGIN
    SELECT string_agg(key, ',' ORDER BY key) INTO campos
    FROM jsonb_each(anterior || novo)
    WHERE anterior -> key IS DISTINCT FROM novo -> key
      AND key NOT IN ('atualizado_em');
    IF campos IS NULL THEN RETURN NULL; END IF;
    INSERT INTO dc.auditoria(usuario_id,sistema_origem_id,ator_externo_id,
        acao,entidade,registro_id,ocorrido_em,motivo,campos_alterados,correlacao)
    VALUES (nullif(current_setting('app.usuario_id',true),'')::uuid,
        nullif(current_setting('app.sistema_origem_id',true),'')::uuid,
        'database:' || session_user, TG_OP,TG_TABLE_NAME,
        coalesce((novo->>'id')::uuid,(anterior->>'id')::uuid),clock_timestamp(),
        nullif(current_setting('app.motivo',true),''),campos,
        nullif(current_setting('app.correlacao',true),'')) RETURNING id INTO a;
    -- Values are restricted to cadastral/business fields; never duplicate binary or raw payloads.
    IF TG_OP = 'UPDATE' THEN
        FOR item IN SELECT key FROM jsonb_each(anterior)
            WHERE anterior -> key IS DISTINCT FROM novo -> key
              AND key NOT IN ('atualizado_em','referencia_payload','referencia_resposta',
                'hash_conteudo','chave_armazenamento','identificador_autenticacao')
        LOOP
            INSERT INTO dc.historico_dado(auditoria_id,campo,valor_anterior,valor_novo)
            VALUES(a,item.key,anterior->>item.key,novo->>item.key);
        END LOOP;
    END IF;
    RETURN NULL;
END $$;

CREATE FUNCTION dc.bloquear_alteracao() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% é imutável; registre uma nova versão ou compensação', TG_TABLE_NAME;
END $$;

DO $$
DECLARE t record;
BEGIN
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname='dc' LOOP
        EXECUTE format('CREATE TRIGGER a_preparar BEFORE INSERT OR UPDATE ON dc.%I FOR EACH ROW EXECUTE FUNCTION dc.preparar_registro()',t.tablename);
        IF t.tablename NOT IN ('auditoria','historico_dado','historico_protocolo') THEN
            EXECUTE format('CREATE TRIGGER z_auditar AFTER INSERT OR UPDATE OR DELETE ON dc.%I FOR EACH ROW EXECUTE FUNCTION dc.auditar()',t.tablename);
        END IF;
        IF t.tablename IN ('auditoria','historico_dado','historico_protocolo','documento_emitido',
            'area_geografica','observacao_ambiental','previsao_ambiental','registro_externo',
            'vinculo_importacao','procedimento_operacional','etapa_procedimento') THEN
            EXECUTE format('CREATE TRIGGER b_imutavel BEFORE UPDATE OR DELETE ON dc.%I FOR EACH ROW EXECUTE FUNCTION dc.bloquear_alteracao()',t.tablename);
        END IF;
    END LOOP;
END $$;

CREATE FUNCTION dc.protocolo_historico() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF TG_OP='INSERT' OR NEW.situacao IS DISTINCT FROM OLD.situacao THEN
        INSERT INTO dc.historico_protocolo(protocolo_id,situacao_anterior,situacao_nova,
            ocorrido_em,autor_id,origem,observacao)
        VALUES(NEW.id,CASE WHEN TG_OP='UPDATE' THEN OLD.situacao END,NEW.situacao,
            clock_timestamp(),nullif(current_setting('app.usuario_id',true),'')::uuid,
            'database',coalesce(nullif(current_setting('app.motivo',true),''),NEW.motivo_encerramento));
        IF TG_OP='UPDATE' AND OLD.situacao IN ('encerrado','cancelado')
          AND NEW.situacao NOT IN ('encerrado','cancelado') THEN
            IF nullif(current_setting('app.motivo',true),'') IS NULL THEN
                RAISE EXCEPTION 'Reabertura exige app.motivo';
            END IF;
            UPDATE dc.ocorrencia SET situacao='em_atendimento'
            WHERE id=NEW.ocorrencia_id AND situacao IN ('concluida','cancelada');
        END IF;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER protocolo_historico AFTER INSERT OR UPDATE ON dc.protocolo
FOR EACH ROW EXECUTE FUNCTION dc.protocolo_historico();

CREATE FUNCTION dc.validar_relacoes() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
DECLARE p uuid; o uuid; i uuid; origem uuid; destino uuid;
BEGIN
    IF TG_TABLE_NAME='ocorrencia' THEN
        IF NEW.imovel_id IS NOT NULL AND NOT EXISTS
          (SELECT 1 FROM dc.imovel WHERE id=NEW.imovel_id AND local_id=NEW.local_id) THEN
            RAISE EXCEPTION 'Imóvel e local da ocorrência incompatíveis';
        END IF;
        IF NEW.situacao='concluida' AND EXISTS
          (SELECT 1 FROM dc.protocolo WHERE ocorrencia_id=NEW.id AND situacao NOT IN ('encerrado','cancelado')) THEN
            RAISE EXCEPTION 'Ocorrência tem protocolos abertos';
        END IF;
    ELSIF TG_TABLE_NAME='protocolo' THEN
        PERFORM 1 FROM dc.ocorrencia WHERE id=NEW.ocorrencia_id FOR UPDATE;
        IF TG_OP='UPDATE' AND (NEW.numero<>OLD.numero OR NEW.ocorrencia_id<>OLD.ocorrencia_id) THEN
            RAISE EXCEPTION 'Número e ocorrência do protocolo são imutáveis';
        END IF;
        IF NEW.situacao NOT IN ('encerrado','cancelado') AND EXISTS
          (SELECT 1 FROM dc.ocorrencia WHERE id=NEW.ocorrencia_id AND situacao IN ('concluida','cancelada'))
          AND NOT (TG_OP='UPDATE' AND OLD.situacao IN ('encerrado','cancelado')) THEN
            RAISE EXCEPTION 'Reabra a ocorrência antes de abrir protocolo';
        END IF;
        IF NEW.situacao IN ('encerrado','cancelado') AND
          (EXISTS(SELECT 1 FROM dc.tarefa_atendimento WHERE protocolo_id=NEW.id AND situacao NOT IN ('concluida','cancelada'))
          OR EXISTS(SELECT 1 FROM dc.encaminhamento WHERE protocolo_id=NEW.id AND situacao NOT IN ('concluido','cancelado'))) THEN
            RAISE EXCEPTION 'Protocolo possui ações pendentes';
        END IF;
    ELSIF TG_TABLE_NAME IN ('tarefa_atendimento','encaminhamento') THEN
        PERFORM 1 FROM dc.protocolo WHERE id=NEW.protocolo_id FOR UPDATE;
        IF NEW.situacao NOT IN ('concluida','concluido','cancelada','cancelado') AND EXISTS
          (SELECT 1 FROM dc.protocolo WHERE id=NEW.protocolo_id AND situacao IN ('encerrado','cancelado')) THEN
            RAISE EXCEPTION 'Protocolo encerrado não aceita ações abertas';
        END IF;
        IF TG_TABLE_NAME='tarefa_atendimento' THEN
          IF NEW.encaminhamento_id IS NOT NULL AND NOT EXISTS
          (SELECT 1 FROM dc.encaminhamento WHERE id=NEW.encaminhamento_id AND protocolo_id=NEW.protocolo_id) THEN
            RAISE EXCEPTION 'Encaminhamento de outro protocolo';
          END IF;
        END IF;
    ELSIF TG_TABLE_NAME='registro_importado' THEN
        SELECT sistema_origem_id INTO origem FROM dc.registro_externo WHERE id=NEW.registro_externo_id;
        SELECT sistema_origem_id INTO destino FROM dc.lote_importacao WHERE id=NEW.lote_id;
        IF origem IS DISTINCT FROM destino THEN RAISE EXCEPTION 'Origens de lote e registro divergem'; END IF;
        IF TG_OP='UPDATE' AND (NEW.registro_externo_id<>OLD.registro_externo_id OR NEW.lote_id<>OLD.lote_id
          OR NEW.versao_origem<>OLD.versao_origem OR NEW.hash_conteudo<>OLD.hash_conteudo
          OR NEW.referencia_payload<>OLD.referencia_payload) THEN
            RAISE EXCEPTION 'Conteúdo importado imutável; crie outra versão';
        END IF;
    ELSIF TG_TABLE_NAME='consulta_cad_unico' THEN
        IF TG_OP='UPDATE' AND OLD.resultado<>'pendente' THEN RAISE EXCEPTION 'Consulta respondida é imutável'; END IF;
    ELSIF TG_TABLE_NAME IN ('vistoria','solicitacao_laudo') THEN
        SELECT ocorrencia_id INTO o FROM dc.protocolo WHERE id=NEW.protocolo_id;
        IF NOT EXISTS(SELECT 1 FROM dc.ocorrencia WHERE id=o AND imovel_id=NEW.imovel_id)
          AND NOT EXISTS(SELECT 1 FROM dc.dano WHERE ocorrencia_id=o AND imovel_id=NEW.imovel_id) THEN
            RAISE EXCEPTION 'Imóvel não vinculado à ocorrência';
        END IF;
    ELSIF TG_TABLE_NAME='documento_emitido' THEN
        IF NOT EXISTS(SELECT 1 FROM dc.arquivo WHERE id=NEW.arquivo_id AND situacao='disponivel')
          OR NOT EXISTS(SELECT 1 FROM dc.usuario_interno WHERE id=NEW.emissor_id AND ativo) THEN
            RAISE EXCEPTION 'Documento exige arquivo disponível e emissor ativo';
        END IF;
        IF NEW.vistoria_id IS NOT NULL THEN
            SELECT protocolo_id,imovel_id INTO p,i FROM dc.vistoria WHERE id=NEW.vistoria_id AND situacao='realizada';
            IF p IS DISTINCT FROM NEW.protocolo_id THEN RAISE EXCEPTION 'Vistoria incompatível ou não realizada'; END IF;
        END IF;
        IF NEW.solicitacao_laudo_id IS NOT NULL THEN
            IF NOT EXISTS(SELECT 1 FROM dc.solicitacao_laudo WHERE id=NEW.solicitacao_laudo_id
              AND protocolo_id=NEW.protocolo_id AND (i IS NULL OR imovel_id=i)
              AND situacao IN ('deferida','atendida')) THEN
                RAISE EXCEPTION 'Solicitação incompatível ou não deferida';
            END IF;
        END IF;
        IF NEW.substitui_id IS NOT NULL THEN
            IF NOT EXISTS(SELECT 1 FROM dc.documento_emitido WHERE id=NEW.substitui_id
              AND tipo=NEW.tipo AND numero=NEW.numero AND versao=NEW.versao-1 AND protocolo_id=NEW.protocolo_id) THEN
                RAISE EXCEPTION 'Retificação incompatível';
            END IF;
        ELSIF NEW.versao<>1 THEN RAISE EXCEPTION 'Primeira versão deve ser 1';
        END IF;
    ELSIF TG_TABLE_NAME='material' AND TG_OP='UPDATE' THEN
        IF (NEW.unidade<>OLD.unidade OR NEW.fracionavel<>OLD.fracionavel) AND
          (EXISTS(SELECT 1 FROM dc.item_movimentacao WHERE material_id=NEW.id)
          OR EXISTS(SELECT 1 FROM dc.item_entrega WHERE material_id=NEW.id)) THEN
            RAISE EXCEPTION 'Unidade e fracionamento de material utilizado são imutáveis';
        END IF;
    END IF;
    RETURN NEW;
END $$;
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['ocorrencia','protocolo','encaminhamento','tarefa_atendimento',
      'registro_importado','consulta_cad_unico','vistoria','solicitacao_laudo','documento_emitido','material'] LOOP
        EXECUTE format('CREATE TRIGGER c_relacoes BEFORE INSERT OR UPDATE ON dc.%I FOR EACH ROW EXECUTE FUNCTION dc.validar_relacoes()',t);
    END LOOP;
END $$;

-- Deferred checks allow registering a family and its members in one transaction.
CREATE FUNCTION dc.validar_responsaveis() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF EXISTS(SELECT 1 FROM dc.familia f WHERE f.responsavel_id IS NOT NULL
        AND NOT EXISTS(SELECT 1 FROM dc.membro_familia m WHERE m.familia_id=f.id
          AND m.pessoa_id=f.responsavel_id AND m.inicio<=CURRENT_DATE
          AND (m.fim IS NULL OR m.fim>CURRENT_DATE))) THEN
        RAISE EXCEPTION 'Responsável deve ser membro vigente da família';
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER familia_responsavel AFTER INSERT OR UPDATE ON dc.familia
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.validar_responsaveis();
CREATE CONSTRAINT TRIGGER membro_responsavel AFTER INSERT OR UPDATE OR DELETE ON dc.membro_familia
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION dc.validar_responsaveis();

CREATE FUNCTION dc.atender_solicitacao() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, dc, public AS $$
BEGIN
    IF NEW.solicitacao_laudo_id IS NOT NULL THEN
        UPDATE dc.solicitacao_laudo SET situacao='atendida' WHERE id=NEW.solicitacao_laudo_id;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER documento_atende AFTER INSERT ON dc.documento_emitido
FOR EACH ROW EXECUTE FUNCTION dc.atender_solicitacao();
