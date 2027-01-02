select
    total,
    part,
    expected,
    found
from audit.totals
where expected is distinct from found and explanation is null
