-- 每袋（一份领用单 = 一个归还纸袋）每班只有一个复量台位。
ALTER TABLE return_pieces ADD COLUMN urgent boolean NOT NULL DEFAULT false;

CREATE TABLE bench_reservations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loan_id bigint NOT NULL,
    shift_key text NOT NULL,
    piece_id bigint NOT NULL,
    bench_code text NOT NULL DEFAULT 'REMEASURE-1',
    created_at timestamptz NOT NULL DEFAULT now(),
    -- 同袋同班只占一个台位；并发提交分选时第二个事务在此约束上失败。
    UNIQUE (loan_id, shift_key),
    UNIQUE (piece_id),
    FOREIGN KEY (piece_id, loan_id) REFERENCES return_pieces(id, loan_id) ON DELETE CASCADE
);
CREATE INDEX bench_reservations_shift ON bench_reservations(shift_key);
