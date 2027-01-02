select
    file,
    coalesce(sum(lines) filter (where step <> 'loaded'), 0) as lines_expected,
    coalesce(sum(lines) filter (where step = 'loaded'), 0) as lines_loaded,
    coalesce(sum(amount) filter (where step <> 'loaded'), 0) as amount_expected,
    coalesce(sum(amount) filter (where step = 'loaded'), 0) as amount_loaded
from audit.movements
group by file
having lines_expected <> lines_loaded or amount_expected <> amount_loaded
