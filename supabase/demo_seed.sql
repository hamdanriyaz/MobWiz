begin;

alter table public.menu_items
    add column if not exists emoji text,
    add column if not exists is_service boolean not null default false,
    add column if not exists cost_price numeric(12, 2) not null default 0 check (cost_price >= 0);

update public.menu_items as mi
set cost_price = seed.cost_price
from (values
    ('IPH16PM-256-TI', 3850), ('IPH16P-256-TI', 3450), ('IPH16-128-BK', 2600),
    ('IPH15-128-BL', 2100), ('SAM-S25U-256-TI', 3850), ('SAM-S25P-256-SI', 3250),
    ('SAM-S25-128-NV', 2700), ('SAM-A56-256-GR', 1280), ('PIX-9PXL-256-OB', 3400),
    ('PIX-9-128-OB', 2450), ('APL-IPADAIR-128-BL', 1850), ('SAM-TABS10-256-GR', 2950),
    ('APL-WATCH10-42-JB', 1250), ('SAM-WATCH7-44-GR', 760), ('APL-APP2-USB-C', 690),
    ('APL-APP4-ANC', 510), ('SAM-BUDS3P-SI', 580), ('APL-CHG-30W', 110),
    ('APL-MAGS-CASE16', 125), ('UNV-SCRN-GLASS', 28), ('SVC-SCREEN-GUARD', 5),
    ('SVC-SIM-SETUP', 4), ('SVC-DATA-TRANSFER', 18), ('SVC-PORT-CLEAN', 8),
    ('SVC-SOFTWARE-HELP', 12)
) as seed(sku, cost_price)
where mi.sku = seed.sku
  and mi.cost_price = 0;

alter table public.orders
    add column if not exists points_earned integer,
    add column if not exists is_demo boolean not null default false,
    add column if not exists gross_sales numeric(12, 2),
    add column if not exists gross_profit numeric(12, 2);

alter table public.order_items
    add column if not exists cost_price numeric(12, 2);

alter table public.sales
    add column if not exists daily_gross_sales numeric(14, 2) not null default 0,
    add column if not exists daily_profit numeric(14, 2) not null default 0;

update public.order_items oi
set cost_price = coalesce(mi.cost_price, 0)
from public.menu_items mi
where oi.menu_item_id = mi.id
  and oi.cost_price is null;

update public.order_items
set cost_price = 0
where cost_price is null;

alter table public.order_items
    alter column cost_price set default 0,
    alter column cost_price set not null;

update public.orders o
set gross_sales = coalesce((
        select sum(oi.price * oi.quantity)
        from public.order_items oi
        where oi.order_id = o.id
    ), 0) - o.discount,
    gross_profit = coalesce((
        select sum((oi.price - oi.cost_price) * oi.quantity)
        from public.order_items oi
        where oi.order_id = o.id
    ), 0) - o.discount
where o.gross_sales is null or o.gross_profit is null;

alter table public.orders
    alter column gross_sales set default 0,
    alter column gross_sales set not null,
    alter column gross_profit set default 0,
    alter column gross_profit set not null;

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

update public.menu_items
set cost_price = case sku
    when 'IPH16PM-256-TI' then 3850
    when 'IPH16P-256-TI' then 3450
    when 'IPH16-128-BK' then 2600
    when 'IPH15-128-BL' then 2100
    when 'SAM-S25U-256-TI' then 3850
    when 'SAM-S25P-256-SI' then 3250
    when 'SAM-S25-128-NV' then 2700
    when 'SAM-A56-256-GR' then 1280
    when 'PIX-9PXL-256-OB' then 3400
    when 'PIX-9-128-OB' then 2450
    when 'APL-IPADAIR-128-BL' then 1850
    when 'SAM-TABS10-256-GR' then 2950
    when 'APL-WATCH10-42-JB' then 1250
    when 'SAM-WATCH7-44-GR' then 760
    when 'APL-APP2-USB-C' then 690
    when 'APL-APP4-ANC' then 510
    when 'SAM-BUDS3P-SI' then 580
    when 'APL-CHG-30W' then 110
    when 'APL-MAGS-CASE16' then 125
    when 'UNV-SCRN-GLASS' then 28
    when 'SVC-SCREEN-GUARD' then 5
    when 'SVC-SIM-SETUP' then 4
    when 'SVC-DATA-TRANSFER' then 18
    when 'SVC-PORT-CLEAN' then 8
    when 'SVC-SOFTWARE-HELP' then 12
end
where sku in (
    'IPH16PM-256-TI', 'IPH16P-256-TI', 'IPH16-128-BK', 'IPH15-128-BL',
    'SAM-S25U-256-TI', 'SAM-S25P-256-SI', 'SAM-S25-128-NV', 'SAM-A56-256-GR',
    'PIX-9PXL-256-OB', 'PIX-9-128-OB', 'APL-IPADAIR-128-BL', 'SAM-TABS10-256-GR',
    'APL-WATCH10-42-JB', 'SAM-WATCH7-44-GR', 'APL-APP2-USB-C', 'APL-APP4-ANC',
    'SAM-BUDS3P-SI', 'APL-CHG-30W', 'APL-MAGS-CASE16', 'UNV-SCRN-GLASS',
    'SVC-SCREEN-GUARD', 'SVC-SIM-SETUP', 'SVC-DATA-TRANSFER', 'SVC-PORT-CLEAN',
    'SVC-SOFTWARE-HELP'
)
and cost_price = 0;

update public.sales s
set daily_gross_sales = coalesce((
        select sum(o.gross_sales)
        from public.orders o
        where o.created_at::date = s.date and o.status = 'completed'
    ), 0),
    daily_profit = coalesce((
        select sum(o.gross_profit)
        from public.orders o
        where o.created_at::date = s.date and o.status = 'completed'
    ), 0);

with demo_daily as (
    select created_at::date as sale_date,
           sum(total_amount) as total,
           count(*) as transaction_count,
           sum(gross_sales) as gross_sales,
           sum(gross_profit) as gross_profit
    from public.orders
    where is_demo
    group by created_at::date
)
update public.sales s
set daily_sales = greatest(0, s.daily_sales - d.total),
    transactions = greatest(0, s.transactions - d.transaction_count),
    daily_gross_sales = greatest(0, s.daily_gross_sales - d.gross_sales),
    daily_profit = s.daily_profit - d.gross_profit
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
    v_costs numeric[];
    v_quantity integer;
    v_subtotal numeric(14, 2);
    v_cost_total numeric(14, 2);
    v_discount numeric(12, 2);
    v_tax numeric(12, 2);
    v_total numeric(12, 2);
    v_gross_sales numeric(14, 2);
    v_gross_profit numeric(14, 2);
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
            v_costs := array[]::numeric[];
            v_subtotal := 0;
            v_cost_total := 0;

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
                v_costs := array_append(v_costs, v_item.cost_price);
                v_subtotal := v_subtotal + v_item.price * v_quantity;
                v_cost_total := v_cost_total + v_item.cost_price * v_quantity;
            end loop;

            v_discount := 0;
            if v_customer_id is not null
               and v_customer_points >= 500
               and random() < 0.25 then
                v_discount := round(v_subtotal * 0.05, 2);
            end if;
            v_gross_sales := v_subtotal - v_discount;
            v_gross_profit := v_gross_sales - v_cost_total;
            v_tax := round((v_subtotal - v_discount) * 0.05, 2);
            v_total := v_subtotal - v_discount + v_tax;
            v_points_earned := case
                when v_customer_id is not null then floor(v_total / 50)::integer
                else 0
            end;

            insert into public.orders
                (total_amount, tax, discount, customer_id, payment_method,
                 status, created_at, points_earned, is_demo, gross_sales, gross_profit)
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
                 v_points_earned, true, v_gross_sales, v_gross_profit)
            returning id into v_order_id;

            for v_item_index in 1..v_item_count loop
                insert into public.order_items
                    (order_id, menu_item_id, quantity, price, cost_price)
                values (
                    v_order_id,
                    v_item_ids[v_item_index],
                    v_quantities[v_item_index],
                    v_prices[v_item_index],
                    v_costs[v_item_index]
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

insert into public.sales
    (date, daily_sales, transactions, daily_gross_sales, daily_profit)
select created_at::date, sum(total_amount), count(*), sum(gross_sales), sum(gross_profit)
from public.orders
where is_demo
group by created_at::date
on conflict (date) do update
set daily_sales = public.sales.daily_sales + excluded.daily_sales,
    transactions = public.sales.transactions + excluded.transactions,
    daily_gross_sales = public.sales.daily_gross_sales + excluded.daily_gross_sales,
    daily_profit = public.sales.daily_profit + excluded.daily_profit;

commit;

select count(*) as demo_transactions,
       min(created_at)::date as first_day,
       max(created_at)::date as last_day,
       sum(total_amount) as demo_revenue_aed,
       sum(gross_sales) as demo_gross_sales_aed,
       sum(gross_profit) as demo_gross_profit_aed
from public.orders
where is_demo;
