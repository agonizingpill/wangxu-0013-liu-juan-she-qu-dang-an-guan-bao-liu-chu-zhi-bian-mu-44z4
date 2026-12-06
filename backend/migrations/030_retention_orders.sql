CREATE TABLE retention_holds (
    hold_no text PRIMARY KEY,
    series_code text NOT NULL REFERENCES record_series(code),
    accession text,
    reason text NOT NULL CHECK (length(reason) BETWEEN 8 AND 280),
    imposed_by text NOT NULL,
    imposed_at timestamptz NOT NULL DEFAULT now(),
    lifted_by text,
    lifted_at timestamptz,
    release_note text,
    FOREIGN KEY (series_code, accession) REFERENCES archive_boxes(series_code, accession),
    CHECK ((lifted_at IS NULL) = (lifted_by IS NULL)),
    CHECK ((lifted_at IS NULL) = (release_note IS NULL))
);
CREATE INDEX active_retention_holds ON retention_holds (series_code, accession) WHERE lifted_at IS NULL;
