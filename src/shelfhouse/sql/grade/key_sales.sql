select *
from read_csv(
    getvariable('key') || '/sales.csv',
    header = true,
    columns = {
        'channel': 'varchar',
        'document': 'varchar',
        'line': 'integer',
        'sold_at': 'timestamp',
        'store_code': 'varchar',
        'rep_code': 'varchar',
        'customer_code': 'varchar',
        'product_code': 'varchar',
        'quantity': 'integer',
        'unit_price': 'decimal(12, 2)',
        'discount': 'decimal(12, 2)',
        'total': 'decimal(12, 2)'
    }
)
