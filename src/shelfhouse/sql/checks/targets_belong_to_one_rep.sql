select
    cells.file,
    cells.rep_code,
    cells.month,
    count(*) as rows_in_the_sheet,
    count(reps.rep_key) as rows_with_a_known_rep
from staging.target_cells as cells
left join core.dim_rep as reps on cells.rep_code = reps.rep_key
group by cells.file, cells.rep_code, cells.month
having count(*) > 1 or count(reps.rep_key) = 0
