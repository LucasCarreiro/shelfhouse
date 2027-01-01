select
    rep_code as rep_key,
    month,
    amount as target,
    sent_on,
    file
from staging.target_cells
where outcome = 'target'
qualify row_number() over (partition by rep_code, month order by sent_on desc) = 1
