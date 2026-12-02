CREATE TABLE model_alert_state (
 model_id varchar(40) NOT NULL REFERENCES business_model(id),rule_key varchar(40) NOT NULL,
 release_version integer NOT NULL,cursor_id uuid,last_checked timestamptz,next_run timestamptz NOT NULL DEFAULT now(),
 status varchar(30) NOT NULL DEFAULT 'READY',PRIMARY KEY(model_id,rule_key)
);
CREATE TABLE model_alert_event (
 id uuid PRIMARY KEY,model_id varchar(40) NOT NULL REFERENCES business_model(id),rule_key varchar(40) NOT NULL,
 record_id uuid NOT NULL REFERENCES model_record(id),release_version integer NOT NULL,
 status varchar(20) NOT NULL CHECK(status IN ('OPEN','ACKNOWLEDGED','RESOLVED')),
 occurrence integer NOT NULL DEFAULT 1,opened_at timestamptz NOT NULL DEFAULT now(),checked_at timestamptz NOT NULL DEFAULT now(),
 acknowledged_by varchar(64),acknowledged_at timestamptz,resolved_at timestamptz,
 UNIQUE(model_id,rule_key,record_id)
);
CREATE INDEX model_alert_event_list ON model_alert_event(model_id,status,opened_at DESC,id);
INSERT INTO notification_rule(event,name) VALUES ('MODEL_ALERT','业务风险预警');
