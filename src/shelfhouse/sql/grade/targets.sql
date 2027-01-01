select
    'rep' as part,
    count(expected.rep_code) as expected,
    count(loaded.rep_key) as loaded,
    count(*) filter (where loaded.rep_key is null) as missing,
    count(*) filter (where expected.rep_code is null) as extra,
    count(*) filter (
        where expected.target <> loaded.target or expected.sent_on <> loaded.sent_on
    ) as different
from key.targets as expected
full join warehouse.core.fct_targets as loaded
    on expected.rep_code = loaded.rep_key and expected.month = loaded.month
