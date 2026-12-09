"""CP136A only replaces group selector; native contract, source signals and sizing unchanged.
The frozen D1 gate is evaluated online from completed daily bars, not a date mask."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1])/'native_replay'
here=Path(__file__).resolve().parent
shutil.copy2(here/'CaaeMarketSelector.cs',root/'CaaeShadowSelector.cs')
shutil.copy2(Path(sys.argv[2]),root/'D1HandoffGate.cs')
p=root/'SeedController.cs';s=p.read_text()
old='bool next=caae.Advance(at);'
new='bool next=caae.Advance(host.Server.TimeInUtc,host.Account.Equity,caaeGrowth,Goal);'
assert s.count(old)==1
p.write_text(s.replace(old,new))
print('CP136A_MARKET_SELECTOR_PATCH_APPLIED')
