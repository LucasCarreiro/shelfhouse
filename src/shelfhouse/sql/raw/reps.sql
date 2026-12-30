select *
from read_csv(
    getvariable('deliveries') || '/erp/reps.csv',
    header = true,
    all_varchar = true
)
