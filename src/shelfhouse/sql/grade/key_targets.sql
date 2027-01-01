select *
from read_csv(
    getvariable('key') || '/targets.csv',
    header = true,
    columns = {
        'rep_code': 'varchar',
        'month': 'date',
        'target': 'decimal(14, 2)',
        'sent_on': 'date'
    }
)
