create or replace macro raw.shift_of(file) as
regexp_replace(file, '(_\d+)?\.csv$', '');

create or replace macro staging.amount(written) as
case
    when regexp_full_match(trim(written), '-?(\d+|\d{1,3}(\.\d{3})+),\d{2}')
        then try_cast(replace(replace(trim(written), '.', ''), ',', '.') as decimal(12, 2))
    when regexp_full_match(trim(written), '-?\d+')
        then try_cast(trim(written) as decimal(12, 2))
end;

create or replace macro staging.app_amount(written) as
case
    when contains(written, ',') then staging.amount(written)
    else try_cast(written as decimal(12, 2))
end;

create or replace macro staging.customer_code(written) as
coalesce(
    'C' || lpad(nullif(regexp_extract(written, '^\s*[Cc]?-?(\d{1,5})\s*$', 1), ''), 5, '0'),
    nullif(trim(written), '')
);

create or replace macro staging.label(written) as
upper(left(trim(written), 1)) || lower(substr(trim(written), 2));
