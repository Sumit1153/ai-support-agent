CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('customer', 'manager'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(id),
    expires_at TIMESTAMPTZ NOT NULL
);

-- Money is stored in paise (Rs 499.00 = 49900) to avoid decimal rounding errors.
CREATE TABLE IF NOT EXISTS orders (
    id           SERIAL PRIMARY KEY,
    user_id      INT NOT NULL REFERENCES users(id),
    item         TEXT NOT NULL,
    amount_paise INT NOT NULL CHECK (amount_paise > 0),
    status       TEXT NOT NULL CHECK (status IN ('placed', 'shipped', 'delivered', 'refunded')),
    ordered_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS refund_requests (
    id         SERIAL PRIMARY KEY,
    order_id   INT NOT NULL REFERENCES orders(id),
    reason     TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_by INT REFERENCES users(id),
    decided_at TIMESTAMPTZ
);

-- An order can have only one request that is pending or approved.
CREATE UNIQUE INDEX IF NOT EXISTS one_open_refund_per_order
    ON refund_requests (order_id) WHERE status <> 'rejected';

CREATE TABLE IF NOT EXISTS messages (
    id         SERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(id),
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Audit log: every tool the agent ran, with its input and output.
CREATE TABLE IF NOT EXISTS agent_steps (
    id         SERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(id),
    tool       TEXT NOT NULL,
    input      JSONB NOT NULL,
    output     JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
