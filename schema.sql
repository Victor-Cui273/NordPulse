CREATE TABLE readings (
    event_id uuid PRIMARY KEY,
    device text NOT NULL,
    recorded timestamptz NOT NULL,
    received timestamptz DEFAULT clock_timestamp(),
    temp real NOT NULL, humidity real NOT NULL, voltage real NOT NULL,
    alert text NOT NULL, worker text NOT NULL
);
CREATE INDEX time_idx ON readings(recorded DESC);
CREATE INDEX device_idx ON readings(device, recorded DESC);
CREATE INDEX receive_idx ON readings(received DESC);
CREATE TABLE controls (
    id integer PRIMARY KEY CHECK (id=1),
    hot_until timestamptz,
    rate integer NOT NULL CHECK (rate BETWEEN 1 AND 12)
);
INSERT INTO controls VALUES (1,NULL,1);