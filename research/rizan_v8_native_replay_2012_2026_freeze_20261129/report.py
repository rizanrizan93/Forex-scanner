import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

root=Path(__file__).resolve().parent.parent
out=root/'RIZAN_NATIVE_REPLAY_REPORT'
def wib(value):
    if not value:
        return 'tidak tercapai'
    at=datetime.fromisoformat(value.replace('Z','+00:00'))
    if at.tzinfo is None:
        at=at.replace(tzinfo=timezone.utc)
    return at.astimezone(timezone(timedelta(hours=7))).strftime('%Y-%m-%d %H:%M WIB')

records=json.loads((out/'hasil_replay.json').read_text())
headline=['# Replay C# RIZAN, 2012–2026','',
  'Pengujian memakai engine NovemberReplay V8, modal USD 100, satu dompet, tanpa reset, dan leverage forex 1:200. '
  'Engine menghitung transaksi dan equity dari candle M1 historis dengan jalur intrabar sintetis B. '
  'Rangkaian XAU/EUR memakai cache strategi inti mulai 2019 dan modul tambahan yang dibangkitkan engine. '
  'Varian bootstrap EUR memperpanjang sinyal pembuka fase awal ke 2012. Sumber R66 fase awal serta kernel R28 lengkap masih belum tersedia. '
  'Hasil ini berlaku untuk engine dan konfigurasi yang diuji.',
  '', '| Kandidat | Biaya | Saldo akhir USD | Floating DD | Closed DD | Basket | Basket/bulan | Child fills |',
  '|---|---:|---:|---:|---:|---:|---:|---:|']
for r in records:
    headline.append(f"| {r['profile']} | {r['cost']}× | {r['balance']:,.2f} | {r['floatingDD']:.2f}% | {r['closedDD']:.2f}% | {r['basketCount']:,} | {r['phase']['all']['average']:.2f} | {r['childFills']:,} |")
if any(r['profile']=='V8_CONTROL_EXTENDED_2012' for r in records):
    headline+=['','Kontrol memakai bootstrap dengan cache sinyal mulai 2019. Saldo USD 100 tidak dipakai untuk entry sepanjang 2012–2018. Kontrol ini mengukur efek mengganti bootstrap dengan sinyal yang dimulai pada 2012.']
headline+=['', '## Frekuensi dan perkembangan modal','',
  'Basket dihitung pada bulan entry WIB jika minimal satu order anak terisi. Dataset bulanan memasukkan bulan tanpa entry dan bulan terakhir yang parsial. Kolom child fills mengukur order yang sudah terisi dan tercatat dalam histori posisi.',
  '', '| Kandidat | Biaya | 2012–2018/bulan | 2019–akhir/bulan | Bulan ≥15 | Bulan nol | Selisih ke target 15/bulan |',
  '|---|---:|---:|---:|---:|---:|---:|']
for r in records:
    p=r['phase']
    a=p['all']
    headline.append(f"| {r['profile']} | {r['cost']}× | {p['2012–2018']['average']:.2f} | {p['2019–cutoff']['average']:.2f} | {a['atLeast15']}/{a['months']} | {a['zero']} | {max(0,15*a['months']-a['entries']):,} basket |")
for r in records:
    end18=next(a['End'] for a in r['annual'] if a['Year']==2018)
    seed=r['bootstrap']
    headline+=['',f"**{r['profile']} biaya {r['cost']}×**. Saldo akhir 2018 USD {end18:,.2f}. Handoff ke growth {wib(seed.get('GraduatedUtc'))} "
               f"dengan saldo USD {seed.get('GraduationBalance',0):,.2f}. Saldo dan equity mencapai USD 1.000 pertama kali pada {wib(r['first1000'])}. "
               f"Margin puncak {r['marginPct']:.2f}%. Cutoff {wib(r['cutoffUTC'])}. "
               f"Residual rekonsiliasi kas USD {abs(r['cashResidual']):.6f}."]
headline+=['','## Monte Carlo equity','',
    'Setiap baris memakai 1.000 sampel ulang blok kalender dari equity per jam. Sampel mereplikasi perubahan equity di dalam hari, termasuk posisi terbuka. Floating DD historis berasal dari engine dengan sampling lebih rapat.',
    '', '| Kandidat | Biaya | Blok | Median DD | DD ≥60% |',
    '|---|---:|---:|---:|---:|']
for r in records:
    for mc in r['mc']:
        headline.append(f"| {r['profile']} | {r['cost']}× | {mc['blockDays']} hari | {mc['ddP05P50P95'][1]:.2f}% | {mc['ddAtLeast60Pct']:.1f}% |")
headline+=['','## Pembacaan atribusi rezim','',
  'Atribusi memakai H4 yang telah tutup saat basket dibuka dan memberi label pada hasil run. CSV atribusi merangkum PnL nominal serta return terhadap saldo referensi. Return itu membantu membandingkan kelompok yang dibuka pada skala saldo berbeda. Sampel kecil tetap perlu konfirmasi walk-forward. Lihat catatan peningkatan untuk rangkaian uji router, entry tambahan, dan kontrol risiko.','']
(out/'laporan.md').write_text('\n'.join(headline))
