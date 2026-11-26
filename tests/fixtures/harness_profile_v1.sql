-- Frozen v1 evidence. Load independently of the recorder under test.
PRAGMA user_version = 1;
CREATE TABLE events (
    seq INTEGER PRIMARY KEY,
    operation_id TEXT NOT NULL,
    phase TEXT NOT NULL,
    at TEXT NOT NULL,
    data TEXT NOT NULL,
    UNIQUE (operation_id, phase)
);
INSERT INTO events VALUES
(1,'main','start','2026-11-26T12:00:00Z','{"session":"fixture","crew":"v01","plan":"r1","parent":null,"retry_of":null,"actor":"Main","stage":"launch","kind":"main","source":"host","owner":"search","input":{"inline":"begin"}}'),
(2,'turn','start','2026-11-26T12:00:01Z','{"session":"fixture","crew":"v01","plan":"r1","parent":"main","retry_of":null,"actor":"Main","stage":"launch","kind":"agent_turn","source":"host_turn","owner":"search","model":{"inline":"fixture-model"},"settings":{"unavailable":"host omitted settings"},"input":{"inline":[{"role":"user","content":"inspect"}]}}'),
(3,'turn','finish','2026-11-26T12:00:02Z','{"status":"succeeded","output":{"inline":"done"},"metrics":{"input_tokens":{"value":2,"unit":"tokens","scope":"inclusive"},"output_tokens":{"value":1,"unit":"tokens","scope":"inclusive"},"credits":{"unavailable":"host supplies only weekly quota"},"provider_charge":{"unavailable":"no billing receipt"}}}'),
(4,'main','finish','2026-11-26T12:00:03Z','{"status":"succeeded","output":{"inline":"closed"},"metrics":{}}');
