CREATE TABLE expectations (tenant text, operation text, amount integer NOT NULL, accepted boolean NOT NULL,
    PRIMARY KEY (tenant, operation));
CREATE TABLE receipts (tenant text, event text, PRIMARY KEY (tenant, event));
CREATE TABLE decisions (tenant text, operation text, PRIMARY KEY (tenant, operation));
CREATE TABLE deliveries (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY);
CREATE TABLE stock (singleton boolean PRIMARY KEY CHECK (singleton), remaining integer NOT NULL);
INSERT INTO stock VALUES (true, 8);
CREATE TABLE settlements (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant text NOT NULL, operation text NOT NULL, accepted boolean NOT NULL);
CREATE TABLE reservations (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant text NOT NULL, operation text NOT NULL, amount integer NOT NULL CHECK (amount > 0));
CREATE TABLE jobs (reservation bigint PRIMARY KEY REFERENCES reservations(id),
    tenant text NOT NULL, operation text NOT NULL, amount integer NOT NULL,
    finished boolean NOT NULL DEFAULT false);
