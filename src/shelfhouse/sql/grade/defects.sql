with
recognized as (
    select distinct
        finding,
        file,
        coalesce(document, '') as document,
        coalesce(line, 0) as line
    from warehouse.core.findings
),

planted as (
    select distinct
        defect,
        file,
        coalesce(document, '') as document,
        coalesce(line, 0) as line
    from key.defects
)

select
    coalesce(planted.defect, recognized.finding) as defect,
    count(planted.defect) as planted,
    count(recognized.finding) filter (where planted.defect is not null) as recognized,
    count(planted.defect) filter (where recognized.finding is null) as missed,
    count(recognized.finding) filter (where planted.defect is null) as invented
from planted
full join recognized
    on
        planted.defect = recognized.finding
        and planted.file = recognized.file
        and planted.document = recognized.document
        and planted.line = recognized.line
group by all
order by defect
