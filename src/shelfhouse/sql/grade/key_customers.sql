select *
from read_csv(
    getvariable('key') || '/customers.csv',
    header = true,
    columns = {
        'customer_code': 'varchar',
        'valid_from': 'date',
        'valid_to': 'date',
        'kind': 'varchar',
        'rep_code': 'varchar',
        'status': 'varchar'
    }
)
