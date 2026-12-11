CREATE TABLE return_pieces (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loan_id bigint NOT NULL REFERENCES gauge_loans,
    piece_tag text NOT NULL,
    intake_stamp text,
    status text NOT NULL DEFAULT 'unscored'
        CHECK (status IN ('unscored','can_seat','needs_witness','proposed','seated')),
    hold_reasons text[] NOT NULL DEFAULT '{}',
    suggested_slot text,
    assigned_slot text,
    confidence double precision CHECK (confidence BETWEEN 0 AND 1),
    center_um double precision,
    span_um integer CHECK (span_um >= 0),
    UNIQUE (loan_id,piece_tag),
    UNIQUE (loan_id,assigned_slot),
    UNIQUE (id,loan_id),
    FOREIGN KEY (loan_id,suggested_slot) REFERENCES loan_slots,
    FOREIGN KEY (loan_id,assigned_slot) REFERENCES loan_slots,
    CHECK ((status = 'seated') = (assigned_slot IS NOT NULL))
);
CREATE TABLE return_readings (
    piece_id bigint NOT NULL REFERENCES return_pieces,
    replicate integer NOT NULL CHECK (replicate BETWEEN 1 AND 7),
    reading_um integer NOT NULL CHECK (reading_um BETWEEN 200 AND 5000),
    PRIMARY KEY (piece_id,replicate)
);

CREATE TABLE piece_likelihoods (
    piece_id bigint NOT NULL,
    loan_id bigint NOT NULL,
    slot_code text NOT NULL,
    probability double precision NOT NULL CHECK (probability BETWEEN 0 AND 1),
    PRIMARY KEY (piece_id,slot_code),
    FOREIGN KEY (piece_id,loan_id) REFERENCES return_pieces(id,loan_id),
    FOREIGN KEY (loan_id,slot_code) REFERENCES loan_slots
);
