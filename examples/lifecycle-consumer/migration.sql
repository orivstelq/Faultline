CREATE TABLE run (scope TEXT PRIMARY KEY, watermark INTEGER NOT NULL, received INTEGER NOT NULL);
CREATE TABLE receipts (tenant TEXT, event TEXT, PRIMARY KEY(tenant,event));
CREATE TABLE decisions (tenant TEXT, operation TEXT, PRIMARY KEY(tenant,operation));
CREATE TABLE orders (tenant TEXT, order_id TEXT, version INTEGER NOT NULL, status TEXT NOT NULL, quantity INTEGER NOT NULL, PRIMARY KEY(tenant,order_id));
CREATE TABLE settlements (tenant TEXT, operation TEXT, accepted INTEGER);
CREATE TABLE effects (tenant TEXT, operation TEXT, action TEXT, version INTEGER, quantity INTEGER);
CREATE TABLE jobs (tenant TEXT, operation TEXT, action TEXT, version INTEGER, quantity INTEGER);
CREATE TABLE history (sequence INTEGER PRIMARY KEY, scope TEXT NOT NULL, total INTEGER NOT NULL);
