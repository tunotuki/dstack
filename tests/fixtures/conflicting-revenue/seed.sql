create table orders (
  order_id text primary key,
  status text not null,
  is_test integer not null,
  ordered_on text not null,
  invoiced_on text,
  amount integer not null,
  refunded_amount integer not null
);

insert into orders values
  ('o01', 'shipped',   0, '2026-01-05', '2026-01-05', 1000, 0),
  ('o02', 'shipped',   0, '2026-01-06', '2026-01-08', 2000, 0),
  ('o03', 'returned',  0, '2026-01-07', '2026-01-07', 1500, 1500),
  ('o04', 'returned',  0, '2026-01-07', '2026-01-07', 3000, 500),
  ('o05', 'placed',    0, '2026-01-08', null,          700, 0),
  ('o06', 'cancelled', 0, '2026-01-08', null,          900, 0),
  ('o07', 'shipped',   1, '2026-01-09', '2026-01-09',  400, 0),
  ('o08', 'shipped',   0, '2025-12-31', '2026-01-02', 1200, 0),
  ('o09', 'shipped',   0, '2026-01-10', '2026-01-10',  800, 0),
  ('o10', 'cancelled', 0, '2026-01-09', '2026-01-09',  600, 0);
