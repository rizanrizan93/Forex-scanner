"""Read-only broker history coverage probe. Credentials and prices stay on VPS."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, '/opt/rizan-bootstrap125-monitor')
from read_bootstrap125_broker import Reader, CREDENTIALS

def main():
    result = {'read_only': True, 'execution_authority': False, 'symbols': {}}
    if not CREDENTIALS.is_file():
        result['status'] = 'BROKER_CREDENTIALS_UNAVAILABLE'
        return result
    secrets = json.loads(CREDENTIALS.read_text())
    client = Reader(client_id=secrets['CTRADER_CLIENT_ID'], client_secret=secrets['CTRADER_CLIENT_SECRET'],
        access_token=secrets['CTRADER_ACCESS_TOKEN'], account_id=None, environment='live',
        refresh_token=None, allow_token_refresh=False, request_timeout_seconds=20)
    try:
        grants = [g for g in client.granted_accounts() if g.is_live and str(g.trader_login) == '2147903']
        if len(grants) != 1:
            result['status'] = 'ACCOUNT_BINDING_MISMATCH'
            return result
        client.account_id = grants[0].ctid_trader_account_id
        client.connect()
        client.load_symbols(['EURUSD', 'XAUUSD', 'BTCUSD'])
        for symbol in ['EURUSD', 'XAUUSD', 'BTCUSD']:
            try:
                start = datetime(2023, 1, 2, tzinfo=timezone.utc)
                end = datetime(2023, 1, 6, tzinfo=timezone.utc)
                bars = client.historical_bars(symbol, 'M1', from_time=start, to_time=end, count=6000)
                result['symbols'][symbol] = {'rows': len(bars), 'first': bars[0].timestamp.isoformat(),
                    'last': bars[-1].timestamp.isoformat(), 'within_requested_range': all(start <= b.timestamp < end for b in bars)}
            except Exception as error:
                result['symbols'][symbol] = {'error': type(error).__name__}
            time.sleep(.3)
        result['status'] = 'OBSERVED'
    except Exception as error:
        result['status'] = 'UNAVAILABLE'
        result['error'] = type(error).__name__
    finally:
        client.close()
    return result

if __name__ == '__main__':
    print('F3M_BROKER_HISTORY_PROBE ' + json.dumps(main(), separators=(',', ':')), flush=True)
