CREATE TABLE gauge_loans (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_code text NOT NULL REFERENCES gauge_cases,
    worksheet text NOT NULL UNIQUE,
    borrower text NOT NULL,
    issued_by bigint NOT NULL REFERENCES users,
    bag_seal text UNIQUE,
    state text NOT NULL DEFAULT 'out'
        CHECK (state IN ('out', 'receiving', 'waiting_model', 'needs_calibration', 'sorted', 'stocked')),
    job_id bigint UNIQUE REFERENCES jobs,
    model_digest text,
    model_rows integer CHECK (model_rows >= 0),
    calibration_detail text,
    issued_at timestamptz NOT NULL DEFAULT now(),
    stocked_at timestamptz,
    UNIQUE (id, case_code),
    CHECK ((bag_seal IS NULL) = (state = 'out')),
    CHECK ((stocked_at IS NOT NULL) = (state = 'stocked'))
);
CREATE UNIQUE INDEX one_live_loan_per_case ON gauge_loans(case_code) WHERE stocked_at IS NULL;

CREATE TABLE loan_slots (
    loan_id bigint NOT NULL,
    case_code text NOT NULL,
    slot_code text NOT NULL,
    FOREIGN KEY (loan_id, case_code) REFERENCES gauge_loans(id, case_code),
    FOREIGN KEY (case_code, slot_code) REFERENCES gauge_slots,
    PRIMARY KEY (loan_id,slot_code)
);
