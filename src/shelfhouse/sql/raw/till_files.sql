select parse_filename(file, false, 'both_slash') as file
from glob(getvariable('deliveries') || '/tills/*/*.csv')
