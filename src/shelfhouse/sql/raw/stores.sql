select *
from read_csv(
    getvariable('deliveries') || '/erp/stores.csv',
    header = true,
    all_varchar = true
)
