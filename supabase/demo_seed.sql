begin;

alter table public.menu_items
    add column if not exists emoji text,
    add column if not exists is_service boolean not null default false;

alter table public.orders
    add column if not exists points_earned integer,
    add column if not exists is_demo boolean not null default false;

update public.orders
set points_earned = case
    when customer_id is not null then floor(total_amount / 10)::integer
    else 0
end
where points_earned is null;

alter table public.orders
    alter column points_earned set default 0,
    alter column points_earned set not null;

insert into public.menu_items
    (sku, brand, model, name, category, price, stock, min_stock, max_stock, unit, emoji, is_service)
values
    ('SVC-SCREEN-GUARD', 'MobWiz', 'Screen protector fitting', 'Screen protector fitting', 'Services', 15, 0, 0, 0, 'service', '🛠️', true),
    ('SVC-SIM-SETUP', 'MobWiz', 'SIM card setup', 'SIM card setup & activation', 'Services', 20, 0, 0, 0, 'service', '📱', true),
    ('SVC-DATA-TRANSFER', 'MobWiz', 'Phone data transfer', 'Phone setup & data transfer', 'Services', 49, 0, 0, 0, 'service', '📦', true),
    ('SVC-PORT-CLEAN', 'MobWiz', 'Charging port cleaning', 'Charging port cleaning', 'Services', 25, 0, 0, 0, 'service', '🔌', true),
    ('SVC-SOFTWARE-HELP', 'MobWiz', 'Software troubleshooting', 'Software troubleshooting', 'Services', 35, 0, 0, 0, 'service', '🛠️', true)
on conflict (sku) do nothing;

with demo_daily as (
    select created_at::date as sale_date,
           sum(total_amount) as total,
           count(*) as transaction_count
    from public.orders
    where is_demo
    group by created_at::date
)
update public.sales s
set daily_sales = greatest(0, s.daily_sales - d.total),
    transactions = greatest(0, s.transactions - d.transaction_count)
from demo_daily d
where s.date = d.sale_date;

delete from public.orders where is_demo;

delete from public.sales
where date between current_date - 29 and current_date
  and daily_sales = 0
  and transactions = 0;

insert into public.customers (name, email)
values
    ('Aisha Rahman', 'demo+aisha@example.com'),
    ('Omar Khalid', 'demo+omar@example.com'),
    ('Mariam Saeed', 'demo+mariam@example.com'),
    ('Ravi Menon', 'demo+ravi@example.com'),
    ('Fatima Noor', 'demo+fatima@example.com'),
    ('Yusuf Ali', 'demo+yusuf@example.com'),
    ('Sara Nasser', 'demo+sara@example.com'),
    ('Adam Farooq', 'demo+adam@example.com')
on conflict (email) do update
set name = excluded.name;

update public.customers c
set total_spent = coalesce((
        select sum(o.total_amount)
        from public.orders o
        where o.customer_id = c.id and o.status = 'completed'
    ), 0),
    visits = coalesce((
        select count(*)
        from public.orders o
        where o.customer_id = c.id and o.status = 'completed'
    ), 0),
    points = coalesce((
        select sum(o.points_earned)
        from public.orders o
        where o.customer_id = c.id and o.status = 'completed'
    ), 0)
where c.email like 'demo+%@example.com';

do $$
declare
    v_day date;
    v_order_count integer;
    v_order_index integer;
    v_item_count integer;
    v_item_index integer;
    v_item public.menu_items%rowtype;
    v_customer_id bigint;
    v_customer_points integer;
    v_item_ids bigint[];
    v_quantities integer[];
    v_prices numeric[];
    v_quantity integer;
    v_subtotal numeric(14, 2);
    v_discount numeric(12, 2);
    v_tax numeric(12, 2);
    v_total numeric(12, 2);
    v_points_earned integer;
    v_order_id bigint;
begin
    for v_day in
        select day_value::date
        from generate_series(current_date - 29, current_date, interval '1 day') as days(day_value)
    loop
        v_order_count := 2 + floor(random() * 6)::integer;
        for v_order_index in 1..v_order_count loop
            v_customer_id := null;
            v_customer_points := 0;
            if random() < 0.8 then
                select id, points
                into v_customer_id, v_customer_points
                from public.customers
                where email like 'demo+%@example.com'
                order by random()
                limit 1;
            end if;

            v_item_count := 1 + floor(random() * 3)::integer;
            v_item_ids := array[]::bigint[];
            v_quantities := array[]::integer[];
            v_prices := array[]::numeric[];
            v_subtotal := 0;

            for v_item_index in 1..v_item_count loop
                select * into v_item
                from public.menu_items
                order by random()
                limit 1;

                v_quantity := case
                    when v_item.is_service then 1
                    else 1 + floor(random() * 2)::integer
                end;
                v_item_ids := array_append(v_item_ids, v_item.id);
                v_quantities := array_append(v_quantities, v_quantity);
                v_prices := array_append(v_prices, v_item.price);
                v_subtotal := v_subtotal + v_item.price * v_quantity;
            end loop;

            v_discount := 0;
            if v_customer_id is not null
               and v_customer_points >= 500
               and random() < 0.25 then
                v_discount := round(v_subtotal * 0.05, 2);
            end if;
            v_tax := round((v_subtotal - v_discount) * 0.05, 2);
            v_total := v_subtotal - v_discount + v_tax;
            v_points_earned := case
                when v_customer_id is not null then floor(v_total / 50)::integer
                else 0
            end;

            insert into public.orders
                (total_amount, tax, discount, customer_id, payment_method,
                 status, created_at, points_earned, is_demo)
            values
                (v_total, v_tax, v_discount, v_customer_id,
                 case when random() < 0.65 then 'Cash' else 'Card' end,
                 'completed',
                 v_day::timestamp + make_interval(secs => floor(
                     random() * case
                         when v_day = current_date then extract(epoch from localtime)
                         else 86400
                     end
                 )::integer),
                 v_points_earned, true)
            returning id into v_order_id;

            for v_item_index in 1..v_item_count loop
                insert into public.order_items (order_id, menu_item_id, quantity, price)
                values (
                    v_order_id,
                    v_item_ids[v_item_index],
                    v_quantities[v_item_index],
                    v_prices[v_item_index]
                );
            end loop;

            if v_customer_id is not null then
                update public.customers
                set total_spent = total_spent + v_total,
                    visits = visits + 1,
                    points = points + v_points_earned
                where id = v_customer_id;
            end if;
        end loop;
    end loop;
end;
$$;

insert into public.sales (date, daily_sales, transactions)
select created_at::date, sum(total_amount), count(*)
from public.orders
where is_demo
group by created_at::date
on conflict (date) do update
set daily_sales = public.sales.daily_sales + excluded.daily_sales,
    transactions = public.sales.transactions + excluded.transactions;

commit;

select count(*) as demo_transactions,
       min(created_at)::date as first_day,
       max(created_at)::date as last_day,
       sum(total_amount) as demo_revenue_aed
from public.orders
where is_demo;
