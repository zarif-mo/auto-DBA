-- Development-only PostgreSQL workload for exercising AutoDBA safely.
CREATE TABLE demo_customers (
    customer_id integer PRIMARY KEY,
    full_name text NOT NULL,
    region_code text NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE TABLE demo_regions (
    region_code text PRIMARY KEY,
    region_name text NOT NULL
);

CREATE TABLE demo_orders (
    order_id bigint PRIMARY KEY,
    customer_id integer NOT NULL,
    status text NOT NULL,
    total_amount numeric(12, 2) NOT NULL,
    ordered_at timestamptz NOT NULL
);

-- This table deliberately has no indexes. It is used only to demonstrate
-- advisory sequential-scan and missing-index diagnostics.
CREATE TABLE demo_events (
    event_id bigint NOT NULL,
    customer_email text NOT NULL,
    event_type text NOT NULL,
    created_at timestamptz NOT NULL,
    payload jsonb NOT NULL
);

INSERT INTO demo_regions (region_code, region_name) VALUES
    ('N', 'North'), ('S', 'South'), ('E', 'East'), ('W', 'West'), ('C', 'Central');

INSERT INTO demo_customers (customer_id, full_name, region_code, created_at)
SELECT customer_id,
       'Customer ' || customer_id,
       (ARRAY['N', 'S', 'E', 'W', 'C'])[1 + (customer_id % 5)],
       now() - (customer_id % 720) * interval '1 hour'
FROM generate_series(1, 50000) AS customer_id;

INSERT INTO demo_orders (order_id, customer_id, status, total_amount, ordered_at)
SELECT order_id,
       1 + (order_id % 50000),
       (ARRAY['paid', 'shipped', 'pending', 'cancelled'])[1 + (order_id % 4)],
       round(((order_id % 90000) / 100.0 + 10)::numeric, 2),
       now() - (order_id % 365) * interval '1 day'
FROM generate_series(1, 180000) AS order_id;

INSERT INTO demo_events (event_id, customer_email, event_type, created_at, payload)
SELECT event_id,
       'customer-' || (event_id % 120000) || '@demo.local',
       (ARRAY['page_view', 'search', 'checkout', 'purchase'])[1 + (event_id % 4)],
       now() - (event_id % 100000) * interval '1 minute',
       jsonb_build_object('source', 'demo', 'sequence', event_id)
FROM generate_series(1, 180000) AS event_id;

CREATE INDEX idx_demo_orders_status ON demo_orders(status);
CREATE INDEX idx_demo_orders_ordered_at ON demo_orders(ordered_at);
ANALYZE;
