import gzip,json
from datetime import datetime,timezone
import pytest
from .history_admission import HistoricalAdmission,ff_week,crop,yield_rows
from cbot_bridge.treasury import observations

def test_calendar_uses_dated_metadata_and_no_outcomes():
    days=[{'dateline':1791676800+i*86400,'events':[]} for i in range(7)]
    days[1]['events']=[{'currency':'USD','name':'CPI','dateline':1791808200,'actual':'999999'}]
    body=('window.calendarComponentStates[1] = {days: '+json.dumps(days)+', other: true}').encode()
    a,b,events=ff_week(body)
    assert b-a==7*1440 and events==[1791808200/60]
    days[1]['events'][0]['timeMasked']=True
    with pytest.raises(ValueError):ff_week(('window.calendarComponentStates[1] = {days: '+json.dumps(days)).encode())

def test_range_restores_last_prior_value_and_preserves_exclusive_boundary():
    assert crop([[1,1],[3,2],[7,0]],4,7)==[[4,2]]

def test_historical_prefix_and_tail_readiness(tmp_path):
    archive=tmp_path/'archive.gz';archive.write_bytes(gzip.compress(json.dumps({'from':1,'through':100,'changes':[[1,3],[80,0]],'spread_changes':[[1,.26]],'roll_changes':[[1,5]],'source_sha256':'x'}).encode()))
    h=HistoricalAdmission(archive,tmp_path/'tail.gz')
    assert h.query(10,101)['ready'] is False
    result=h.query(10,100);plain=json.loads(gzip.decompress(__import__('base64').b64decode(result['payload'])))
    assert plain['changes']==[[10,3],[80,0]] and plain['through']==100
    assert plain['historical_macro_vintages_certified'] is False

def test_treasury_official_fields_and_duplicate_conflict():
    prefix='<root xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata" xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices">'
    def row(day,v):return f'<m:properties><d:NEW_DATE>{day}T00:00:00</d:NEW_DATE><d:BC_10YEAR>{v}</d:BC_10YEAR></m:properties>'
    b=(prefix+row('2026-12-14',4.1)+row('2026-12-15',4.2)+'</root>').encode()
    assert observations(b,'DGS10')=={'2026-12-14':4.1,'2026-12-15':4.2}
    with pytest.raises(ValueError):observations((prefix+row('2026-12-14',4.1)+row('2026-12-14',4.2)+'</root>').encode(),'DGS10')

def test_conservative_availability_hides_future_yield():
    rows=yield_rows(b'DATE,DGS10\n2026-12-14,4.1\n2026-12-15,4.2\n2026-12-16,9.9\n','DGS10')
    first=int(datetime(2026,12,17,5,tzinfo=timezone.utc).timestamp()//60)
    assert rows[0][0]==first and abs(rows[0][1]-.1)<1e-12
    assert rows[1][0]>first
