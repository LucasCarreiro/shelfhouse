select *
from read_csv(
    getvariable('deliveries') || '/erp/products.csv',
    header = true,
    all_varchar = true
)
