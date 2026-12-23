-- KOGNIT Native PostgreSQL Row-Level Security (RLS) Setup
-- Target: non-superuser, non-owner application role (kognit_app)
-- Usage: apply as database owner/admin after setting a strong password for kognit_app:
--   psql -U kognit_admin -d kognit_db -v app_password="'<STRONG_PASSWORD>'" -f app/core/rls.sql
--
-- Application sets per-transaction context:
--   SELECT set_config('app.current_user_id', '<uuid>', true);
--   SELECT set_config('app.current_user_role', '<student|admin>', true);
--
-- Note: Global academic tables (courses, documents) intentionally do NOT use user-based RLS.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kognit_app') THEN
        CREATE ROLE kognit_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
END
$$;

-- Password should be set out-of-band via ALTER ROLE kognit_app WITH PASSWORD '...';

GRANT USAGE ON SCHEMA public TO kognit_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO kognit_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO kognit_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO kognit_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO kognit_app;

-- Enable & force RLS on user-owned tables
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS conversations_user_isolation ON conversations;
CREATE POLICY conversations_user_isolation ON conversations
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    )
    WITH CHECK (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS messages_user_isolation ON messages;
CREATE POLICY messages_user_isolation ON messages
    USING (
        EXISTS (
            SELECT 1 FROM conversations c
            WHERE c.id = messages.conversation_id
              AND (
                  c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
                  OR current_setting('app.current_user_role', true) = 'admin'
              )
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM conversations c
            WHERE c.id = messages.conversation_id
              AND c.user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        )
    );

ALTER TABLE long_term_memories ENABLE ROW LEVEL SECURITY;
ALTER TABLE long_term_memories FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS memories_user_isolation ON long_term_memories;
CREATE POLICY memories_user_isolation ON long_term_memories
    USING (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
        OR current_setting('app.current_user_role', true) = 'admin'
    )
    WITH CHECK (
        user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );
