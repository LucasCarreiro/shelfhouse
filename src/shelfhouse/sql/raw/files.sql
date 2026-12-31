select
    file,
    feed,
    digest,
    case
        when feed = 'till_rows' then raw.shift_of(file)
        when feed <> 'order_events' then file
    end as load_unit
from (
    select
        unnest(getvariable('arriving_files')) as file,
        unnest(getvariable('arriving_feeds')) as feed,
        unnest(getvariable('arriving_digests')) as digest
)
