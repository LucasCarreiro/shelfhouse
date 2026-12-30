with
delivered as (
    select
        parse_filename(filename, false, 'both_slash') as file,
        row_number() over () as position,
        * exclude (filename)
    from read_csv(
        getvariable('deliveries') || '/tills/*/*.csv',
        auto_detect = false,
        delim = ';',
        quote = '',
        header = false,
        null_padding = true,
        filename = true,
        columns = {
            'record': 'varchar',
            'till': 'varchar',
            'cashier': 'varchar',
            'receipt': 'varchar',
            'line': 'varchar',
            'sold_at': 'varchar',
            'product': 'varchar',
            'description': 'varchar',
            'customer': 'varchar',
            'quantity': 'varchar',
            'unit_price': 'varchar',
            'discount': 'varchar',
            'total': 'varchar'
        }
    )
)

select
    file,
    row_number() over (partition by file order by position) as row_number,
    * exclude (file, position)
from delivered
