select *
from read_csv(
    getvariable('deliveries') || '/erp/customers.csv',
    header = true,
    all_varchar = true
)
