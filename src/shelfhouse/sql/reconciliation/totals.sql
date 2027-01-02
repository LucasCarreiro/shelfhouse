select
    total,
    count(*) as parts,
    sum(expected) as expected,
    sum(found) as found,
    sum(found - expected) as difference,
    coalesce(string_agg(distinct explanation, ', ' order by explanation), '') as explanation
from audit.totals
group by total
order by total = 'sum of the day in the till files' desc, total
