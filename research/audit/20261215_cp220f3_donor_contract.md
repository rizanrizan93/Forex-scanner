# F3 donor identity: matching parameters do not imply separate native state

[F3 build](https://github.com/rizanrizan93/Forex-scanner/blob/a7730f33f5aec3cbfc59bca2ba3dda5925eca194/.github/workflows/rizan-cp220f3-growth.yml) patches CP205C source. Its `Replay.cs` copy in M5 freeze agrees with the manifest: SHA-256 `c98d99f8265d2fd70c337bc28d63f58da001ec01c2705c7ace8396aa9e74a618`.

Hash-verified F3 base profile `00cf0a1c12a2c0becab7420066f72f15c451cf17e892e486c9bcdac500b60276` (pinned in the rolling extension) and [recovered M5 profile](https://github.com/rizanrizan93/Forex-scanner/blob/3e4e9f87dd66f2f23a588e10a6120c7777cf5839/research/m5_frozen_snapshot/M5_RECOVERED_PROFILE.json) `7cb640055d521e0a4e692beae5b178d90c8744d4eee326e7eeb0073e7f8e3dc7` differ only in explicit JSON keys Id, Year, EndYear and Seed. The M5 BTC settings (128 orders per batch maximum, 600 seconds, BUY target 18, BUY hold 72 hours) already exist in F3's base settings. Do not retune them on the assumption F3 omitted them.

The F patch replaces five portfolio mode references with the active mode. It does **not** create an independent execution host on a mode change. CP205C `Replay.cs` lines 127–140, 175, 189 and 200–201 show one sticky `earlyGraduated` flag and M's use of `EarlyAllows`. Both balance and equity must reach $1,000 to set it, but it stays set after falling below. Entering M at the same current wallet can therefore allow or block new XAU exposure at this upper gate depending on the earlier shared-account path. This is not look-ahead or evidence that the engine should reset state on each mode change. X routes the ordinary growth gate to XAU only, not a fresh CP200 standalone profile load; isolated CP200 uses mask 2 and threshold 1e100.

First preserve the in-flight continuous test and reuse its receipts. In the forced-donor check, compare identical physical prefix, costs, initial wallet and runtime, then record the first difference in eligible intent, reservation, fill and settlement. Check both matched cold hosts and identical current wallets with distinct earlier state. Include the first $1,000 crossing and M re-entry. Separate state effects from wallet cohorts and selector persistence. No new market replay, historical P&L claim, frozen or LIVE change. This fixture mirrors the source's upper gate only:

```python
import itertools
def early_allows(symbol, graduated, mask=5):
    return graduated or bool(mask & {'EUR':1,'XAU':2,'BTC':4}[symbol])
def gate(mode, symbol, graduated, seed_growth=False):
    if symbol=='BTC':
        return (mode=='M' or (mode=='I' and seed_growth)) and early_allows(symbol,graduated)
    return symbol=='XAU' if mode=='X' else (mode=='M' or seed_growth) and early_allows(symbol,graduated)
def state(marks):
    graduated=False
    for balance,equity in marks:
        graduated |= balance>=1000 and equity>=1000
    return graduated,marks[-1]
def allowed(mode, graduated):
    return [s for s in ('EUR','XAU','BTC') if gate(mode,s,graduated)]
never=state([(500,500),(800,800)])
past=state([(1000,1000),(800,800)])
split=state([(1000,999),(800,800)])
assert never[1]==past[1]==split[1]
assert allowed('M',never[0])==allowed('M',split[0])==['EUR','BTC']
assert allowed('M',past[0])==['EUR','XAU','BTC']
for grad,seed in itertools.product((False,True),repeat=2):
    assert [s for s in ('EUR','XAU','BTC') if gate('X',s,grad,seed)]==['XAU']
print('PASS: same current wallet, different prior graduation changes M-mode upper entry gate; X remains XAU-only')
```
