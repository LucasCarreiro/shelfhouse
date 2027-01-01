create or replace macro raw.shift_of(file) as
regexp_replace(file, '(_\d+)?\.csv$', '');
