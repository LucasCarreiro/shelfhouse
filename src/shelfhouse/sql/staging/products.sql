select
    lpad(trim(code), 6, '0') as product_code,
    trim(name) as product_name,
    staging.label(category) as category,
    list_price::decimal(12, 2) as list_price
from raw.products
