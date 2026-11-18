BEGIN;

ALTER TABLE model_calls
    ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'completed',
    ALTER COLUMN response DROP NOT NULL,
    ADD CONSTRAINT ck_model_calls_status_response
        CHECK (
            (status = 'completed' AND response IS NOT NULL)
            OR
            (status = 'failed' AND response IS NULL)
        );

COMMIT;