-- Izpilda vienreiz esošajā PlanMingle datubāzē ar tabulu īpašnieka tiesībām.
BEGIN;
SET LOCAL search_path TO planmingle;
LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE;

-- ICU vienādi apstrādā arī latviešu lielos un mazos burtus dažādos serveros.
CREATE UNIQUE INDEX users_nickname_lower ON users (lower(nickname COLLATE "und-x-icu"));

-- Katra dalībniece vienlaikus var izsniegt vienu vienreizēju saiti.
CREATE TABLE invitations (
    inviter_id integer PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    token_hash bytea UNIQUE NOT NULL,
    expires_at timestamptz NOT NULL
);

GRANT SELECT ON invitations TO planmingle_app;
GRANT INSERT (nickname,avatar,pin_hash), UPDATE (nickname,avatar) ON users TO planmingle_app;
GRANT INSERT, DELETE, UPDATE (token_hash,expires_at) ON invitations TO planmingle_app;

-- Pēc demonstrācijas datu kopēšanas nākamais ID nedrīkst sakrist ar jau lietotu.
SELECT setval(pg_get_serial_sequence('users','id'),
              greatest((SELECT max(id) FROM users), (SELECT last_value FROM users_id_seq)));
COMMIT;
