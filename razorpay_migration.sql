-- Run this once in the MySQL database used by CampusLoop.
-- It stores Razorpay references against completed marketplace transactions.
-- If you already added any of these columns, omit those individual ALTER clauses.

ALTER TABLE transactions
    ADD COLUMN razorpay_order_id VARCHAR(64) NULL,
    ADD COLUMN razorpay_payment_id VARCHAR(64) NULL,
    ADD COLUMN razorpay_signature VARCHAR(128) NULL;

CREATE UNIQUE INDEX uq_transactions_razorpay_payment_id
    ON transactions (razorpay_payment_id);
