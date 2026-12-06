CREATE TABLE audit_batches (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_no text NOT NULL UNIQUE CHECK (batch_no ~ '^[A-Z0-9-]{3,32}$'),
    requested_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expected_reviews integer NOT NULL CHECK (expected_reviews BETWEEN 1 AND 2),
    target_size integer NOT NULL CHECK (target_size >= 1),
    sample_size integer NOT NULL CHECK (sample_size >= 1 AND sample_size <= target_size),
    min_inclusion double precision NOT NULL CHECK (min_inclusion > 0 AND min_inclusion <= 1),
    draw_seed text NOT NULL,
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'reported')),
    estimated_misclassifications double precision,
    reported_at timestamptz
);

CREATE TABLE audit_batch_boxes (
    batch_id bigint NOT NULL REFERENCES audit_batches(id),
    accession text NOT NULL REFERENCES archive_boxes(accession),
    permanent_score double precision NOT NULL CHECK (permanent_score BETWEEN 0 AND 1),
    draw_weight double precision NOT NULL CHECK (draw_weight >= 0),
    inclusion_probability double precision NOT NULL
        CHECK (inclusion_probability > 0 AND inclusion_probability <= 1),
    selected boolean NOT NULL,
    selection_rank integer,
    PRIMARY KEY (batch_id, accession)
);
CREATE INDEX audit_batch_boxes_selected ON audit_batch_boxes (batch_id) WHERE selected;

CREATE TABLE audit_reviews (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id bigint NOT NULL,
    accession text NOT NULL,
    reviewer text NOT NULL,
    is_misclassified boolean NOT NULL,
    actual_category text NOT NULL CHECK (actual_category IN ('short', 'extended', 'permanent')),
    note text,
    reviewed_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (batch_id, accession) REFERENCES audit_batch_boxes (batch_id, accession),
    UNIQUE (batch_id, accession, reviewer)
);
CREATE INDEX audit_reviews_pending ON audit_reviews (batch_id, accession);
