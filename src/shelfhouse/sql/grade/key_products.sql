select *
from read_csv(
    getvariable('key') || '/products.csv',
    header = true,
    columns = {
        'product_code': 'varchar',
        'valid_from': 'date',
        'valid_to': 'date',
        'category': 'varchar',
        'list_price': 'decimal(12, 2)'
    }
)
