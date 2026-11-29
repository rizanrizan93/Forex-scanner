import pandas as pd
T=lambda d:pd.Timestamp(d,tz='UTC').value//60_000_000_000
