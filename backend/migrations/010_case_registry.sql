CREATE TABLE gauge_cases (
    code text PRIMARY KEY,
    label text NOT NULL,
    inspection_note text NOT NULL
);
CREATE TABLE gauge_slots (
    case_code text NOT NULL REFERENCES gauge_cases,
    slot_code text NOT NULL,
    engraved_stamp text NOT NULL UNIQUE,
    pitch_um integer NOT NULL CHECK (pitch_um BETWEEN 200 AND 5000),
    PRIMARY KEY (case_code, slot_code),
    UNIQUE (case_code, pitch_um)
);
CREATE TABLE reference_readings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_code text NOT NULL,
    slot_code text NOT NULL,
    coupon text NOT NULL,
    reading_um integer NOT NULL CHECK (reading_um BETWEEN 200 AND 5000),
    FOREIGN KEY (case_code, slot_code) REFERENCES gauge_slots,
    UNIQUE (case_code, slot_code, coupon)
);
