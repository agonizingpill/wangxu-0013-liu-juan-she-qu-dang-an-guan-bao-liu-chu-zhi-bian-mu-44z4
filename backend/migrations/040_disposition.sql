CREATE TABLE disposition_proposals (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    accession text NOT NULL REFERENCES archive_boxes(accession),
    assessment_id bigint NOT NULL,
    chosen_category text NOT NULL CHECK (chosen_category IN ('short', 'extended')),
    review_note text,
    proposed_by text NOT NULL,
    proposed_at timestamptz NOT NULL DEFAULT now(),
    withdrawn_at timestamptz,
    FOREIGN KEY (accession, assessment_id) REFERENCES catalog_assessments (accession, id),
    UNIQUE (id, accession)
);
CREATE UNIQUE INDEX active_box_proposal ON disposition_proposals (accession) WHERE withdrawn_at IS NULL;

CREATE TABLE disposition_manifests (
    manifest_no text PRIMARY KEY,
    series_code text NOT NULL REFERENCES record_series(code),
    dispatch_ref text NOT NULL UNIQUE CHECK (length(dispatch_ref) BETWEEN 3 AND 96),
    signed_by text NOT NULL,
    signed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (manifest_no, series_code)
);

CREATE TABLE disposition_manifest_lines (
    manifest_no text NOT NULL,
    series_code text NOT NULL,
    accession text PRIMARY KEY,
    proposal_id bigint NOT NULL UNIQUE,
    seal text NOT NULL,
    FOREIGN KEY (manifest_no, series_code) REFERENCES disposition_manifests (manifest_no, series_code),
    FOREIGN KEY (series_code, accession) REFERENCES archive_boxes (series_code, accession),
    FOREIGN KEY (proposal_id, accession) REFERENCES disposition_proposals (id, accession)
);
