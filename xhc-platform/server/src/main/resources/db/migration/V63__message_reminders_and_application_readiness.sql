ALTER TABLE inbox_message ADD COLUMN snoozed_until timestamptz;
CREATE INDEX inbox_message_reminder_idx ON inbox_message(recipient,snoozed_until) WHERE snoozed_until IS NOT NULL;
ALTER TABLE mobile_application ADD COLUMN availability varchar(20) NOT NULL DEFAULT 'AVAILABLE' CHECK (availability IN ('AVAILABLE','PREPARING'));
ALTER TABLE mobile_application ADD COLUMN availability_note varchar(200) NOT NULL DEFAULT '';
