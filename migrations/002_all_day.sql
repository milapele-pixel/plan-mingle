-- Esošie stundu pasākumi saglabā savu ilgumu un pieejamību.
BEGIN;
SET LOCAL search_path TO planmingle;
ALTER TABLE events ALTER COLUMN duration DROP NOT NULL;
ALTER TABLE availability DROP CONSTRAINT availability_slot_check;
ALTER TABLE availability ADD CONSTRAINT availability_slot_check CHECK (
    (extract(hour FROM slot) BETWEEN 8 AND 22 OR extract(hour FROM slot) = 0)
    AND date_trunc('hour',slot) = slot
);
COMMIT;
