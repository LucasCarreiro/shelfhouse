select
    delivered.file,
    delivered.row_number,
    count(lines.outcome) as outcomes
from raw.till_rows as delivered
left join staging.till_lines as lines
    on delivered.file = lines.file and delivered.row_number = lines.row_number
where delivered.row_number > 1 and delivered.record is distinct from 'T'
group by delivered.file, delivered.row_number
having count(lines.outcome) <> 1
