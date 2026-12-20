"""Official Treasury 10-year yields using the frozen FRED availability rule."""
from datetime import timedelta
from xml.etree import ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
import math
M='{http://schemas.microsoft.com/ado/2007/08/dataservices/metadata}'
D='{http://schemas.microsoft.com/ado/2007/08/dataservices}'
def observations(body,series):
    column={'DGS10':'BC_10YEAR','DFII10':'TC_10YEAR'}[series]
    rows={}
    for props in ET.fromstring(body).iter(M+'properties'):
        day=props.find(D+'NEW_DATE');value=props.find(D+column)
        if day is None or value is None or not day.text or not value.text:continue
        day=day.text[:10];number=float(value.text)
        if not math.isfinite(number) or day in rows and rows[day]!=number:raise ValueError('TREASURY_DUPLICATE_OR_INVALID')
        rows[day]=number
    if len(rows)<2:raise ValueError('TREASURY_EMPTY')
    return rows

def series_csv(series,now,fetch):
    dataset='daily_treasury_yield_curve' if series=='DGS10' else 'daily_treasury_real_yield_curve'
    def year(y):
        url=f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data={dataset}&field_tdr_date_value={y}'
        return observations(fetch(url,now,timedelta(hours=1)),series)
    with ThreadPoolExecutor(max_workers=2) as pool:
        sets=list(pool.map(year,[now.year-1,now.year]))
    rows={}
    for values in sets:rows.update(values)
    return ('DATE,'+series+'\n'+''.join(f'{day},{value:.17g}\n' for day,value in sorted(rows.items()))).encode()

def point(series,now):
    from .feeds import macro_point,fetch
    return macro_point(series_csv(series,now,fetch),series,now)
