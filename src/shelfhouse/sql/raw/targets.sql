with
delivered as (
    select
        parse_filename(filename, false, 'both_slash') as file,
        row_number() over () as position,
        * exclude (filename)
    from read_csv(
        getvariable('arriving_paths'),
        auto_detect = false,
        delim = ';',
        quote = '"',
        header = false,
        null_padding = true,
        filename = true,
        columns = {
            'rep': 'varchar',
            'name': 'varchar',
            'first_month': 'varchar',
            'second_month': 'varchar',
            'third_month': 'varchar'
        }
    )
)

select
    file,
    row_number() over (partition by file order by position) as row_number,
    * exclude (file, position),
    file as load_unit
from delivered
