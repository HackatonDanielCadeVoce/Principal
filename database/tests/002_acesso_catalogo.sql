-- Requires CREATEROLE (use an isolated development/test database).
DO $$
DECLARE
    papel text := 'dc_public_test_' || replace(gen_random_uuid()::text,'-','');
    negado boolean := false;
BEGIN
    IF (SELECT count(*) FROM information_schema.tables WHERE table_schema='dc' AND table_type='BASE TABLE')<>63 THEN
        RAISE EXCEPTION 'Esperadas 63 tabelas do modelo';
    END IF;
    IF NOT EXISTS(SELECT 1 FROM pg_extension WHERE extname='postgis') THEN RAISE EXCEPTION 'PostGIS ausente'; END IF;
    IF EXISTS(SELECT 1 FROM dc.perfil_permissao pp JOIN dc.perfil_acesso p ON p.id=pp.perfil_id
      JOIN dc.permissao m ON m.id=pp.permissao_id
      WHERE p.codigo='administrador_acesso' AND m.codigo<>'acesso.gerenciar') THEN
        RAISE EXCEPTION 'Administrador de acesso recebeu permissão operacional';
    END IF;
    EXECUTE format('CREATE ROLE %I NOLOGIN',papel);
    EXECUTE format('GRANT USAGE ON SCHEMA publico TO %I',papel);
    EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA publico TO %I',papel);
    EXECUTE format('SET LOCAL ROLE %I',papel);
    PERFORM count(*) FROM publico.alertas;
    PERFORM count(*) FROM publico.areas;
    PERFORM count(*) FROM publico.alertas_areas;
    PERFORM count(*) FROM publico.abrigos;
    BEGIN
        PERFORM count(*) FROM dc.pessoa;
    EXCEPTION WHEN insufficient_privilege THEN negado:=true;
    END;
    IF NOT negado THEN RAISE EXCEPTION 'Papel público teve acesso a pessoas'; END IF;
    negado:=false;
    BEGIN
        PERFORM count(*) FROM public.schema_migrations;
    EXCEPTION WHEN insufficient_privilege THEN negado:=true;
    END;
    IF NOT negado THEN RAISE EXCEPTION 'Papel público teve acesso às migrações'; END IF;
    RESET ROLE;
    RAISE NOTICE 'Catálogos, extensão e isolamento da leitura pública: OK';
END $$;
