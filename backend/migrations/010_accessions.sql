CREATE TABLE record_series (
    code text PRIMARY KEY CHECK (code ~ '^[A-Z0-9-]{3,32}$'),
    title text NOT NULL CHECK (length(title) BETWEEN 3 AND 120),
    custodian text NOT NULL CHECK (length(custodian) BETWEEN 2 AND 80),
    entered_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE archive_boxes (
    accession text PRIMARY KEY CHECK (accession ~ '^[A-Z0-9-]{3,32}$'),
    series_code text NOT NULL REFERENCES record_series(code),
    description text NOT NULL CHECK (length(description) BETWEEN 8 AND 800),
    closed_on date NOT NULL,
    seal text NOT NULL UNIQUE CHECK (seal ~ '^[A-Z0-9-]{3,32}$'),
    shelf text NOT NULL CHECK (length(shelf) BETWEEN 2 AND 40),
    UNIQUE (series_code, accession)
);
CREATE INDEX archive_boxes_by_series ON archive_boxes (series_code, accession);
