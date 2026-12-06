CREATE TABLE retention_examples (
    sample_no text PRIMARY KEY,
    description text NOT NULL UNIQUE CHECK (length(description) BETWEEN 8 AND 800),
    category text NOT NULL CHECK (category IN ('short', 'extended', 'permanent')),
    source_ref text NOT NULL CHECK (length(source_ref) BETWEEN 3 AND 96),
    verified_by text NOT NULL
);

CREATE TABLE catalog_assessments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    accession text NOT NULL REFERENCES archive_boxes(accession),
    category text NOT NULL CHECK (category IN ('short', 'extended', 'permanent')),
    confidence double precision NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    scores jsonb NOT NULL CHECK (jsonb_typeof(scores) = 'object'),
    training_digest text NOT NULL CHECK (length(training_digest) = 64),
    training_count integer NOT NULL CHECK (training_count >= 9),
    matched_terms integer NOT NULL CHECK (matched_terms >= 0),
    assessed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (accession, id)
);
