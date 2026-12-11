CREATE TABLE return_witnesses (
    piece_id bigint PRIMARY KEY,
    loan_id bigint NOT NULL,
    proposed_slot text NOT NULL,
    observed_stamp text NOT NULL,
    noted_by bigint NOT NULL REFERENCES users,
    inspection_note text NOT NULL,
    confirmed_by bigint REFERENCES users,
    confirmed_at timestamptz,
    FOREIGN KEY (piece_id,loan_id) REFERENCES return_pieces(id,loan_id),
    FOREIGN KEY (loan_id,proposed_slot) REFERENCES loan_slots,
    CHECK ((confirmed_by IS NULL) = (confirmed_at IS NULL)),
    CHECK (confirmed_by IS NULL OR confirmed_by <> noted_by)
);
