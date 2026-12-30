select *
from read_csv(
    getvariable('key') || '/defects.csv',
    header = true,
    columns = {
        'defect': 'varchar',
        'file': 'varchar',
        'document': 'varchar',
        'line': 'integer'
    }
)
