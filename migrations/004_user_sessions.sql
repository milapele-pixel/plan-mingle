-- Esošajā datubāzē vienreiz izpilda shēmas īpašnieks.
BEGIN;
CREATE TABLE planmingle.user_sessions (
    token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
    user_id integer NOT NULL REFERENCES planmingle.users ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX user_sessions_user_expiry ON planmingle.user_sessions (user_id, expires_at);
GRANT SELECT, INSERT, DELETE ON planmingle.user_sessions TO planmingle_app;
COMMIT;
