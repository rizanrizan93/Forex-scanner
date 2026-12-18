#!/usr/bin/env python3
"""Connect the historical donor wallets to Medium's in-memory evidence interface."""
import argparse
from pathlib import Path
import shutil


def change(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"Unexpected native source at {old[:90]!r}")
    return code.replace(old, new, 1)


def apply(root):
    native = root / "native_replay"
    path = native / "ApiStubs.cs"
    code = change(path.read_text(), "public Action? BeforeMarketFill;",
                  "public Action? BeforeMarketFill;public Action<DateTime,string>? OnFillEvidence;")
    code = change(code, "Positions.Add(pos);Account.Balance-=actualVolume*feeUnit;Mark();return",
                  'Positions.Add(pos);Account.Balance-=actualVolume*feeUnit;Mark();OnFillEvidence?.Invoke(pos.EntryTime,"entry");return')
    code = change(code, "Swap=p.Swap});Mark();return new(){Position=p};",
                  'Swap=p.Swap});Mark();OnFillEvidence?.Invoke(Server.TimeInUtc,"close");return new(){Position=p};')
    path.write_text(code)

    path = native / "Replay.cs"
    code = change(path.read_text(), "readonly Cp220GrowthSelector growthSelector=new();",
                  '''readonly Cp220GrowthSelector growthSelector;
 Action<DateTime,string,double>? walletEvidence;
 public void FinishWalletEvidence(){walletEvidence=null;host.OnFillEvidence=null;}''')
    code = change(code, "IReadOnlyList<SeedPoint>? generatedSeeds=null){bd=b;bt=tb;",
                  '''IReadOnlyList<SeedPoint>? generatedSeeds=null,Cp220GrowthSelector? medium=null,
    Action<DateTime,string,double>? evidence=null){
  growthSelector=medium??new Cp220GrowthSelector();
  walletEvidence=evidence;
  if(evidence!=null)host.OnFillEvidence=(at,kind)=>evidence(at,kind,0);
  bd=b;bt=tb;''')
    code = change(code, "cashEvents.Add(new{At=host.Server.TimeInUtc,Balance=host.Account.Balance});lastCash=",
                  '''cashEvents.Add(new{At=host.Server.TimeInUtc,Balance=host.Account.Balance});
 walletEvidence?.Invoke(host.Server.TimeInUtc,"cash",host.Account.Balance);lastCash=''')
    code = change(code, "RecordBtc();if(at.Minute==0)curve.Add(new{At=at,Equity=host.Account.Equity,Balance=host.Account.Balance,Peak=peak,DD=dd*100});end=at.AddMinutes(1);",
                  '''RecordBtc();end=at.AddMinutes(1);
   if(at.Minute==0){
    curve.Add(new{At=at,Equity=host.Account.Equity,Balance=host.Account.Balance,Peak=peak,DD=dd*100});
    // The ledger labels this mark with the minute open. Publish only after
    // the minute close and any later synthetic fill included in the mark.
    walletEvidence?.Invoke(_clock>end?_clock:end,"equity",host.Account.Equity);
   }''')
    anchor = 'if(args.Length>0&&args[0]=="--f3m-a3-receipt")'
    code = change(code, anchor,
                  'if(args.Length==1&&args[0]=="--f3m-a7c-evidence-selftest"){F3mWalletEvidence.SelfTest();return;}\n'+anchor)
    path.write_text(code)

    path = native / "F3mHistoricalWallets.cs"
    code = change(path.read_text(), "F3mWalletArm[] Arms, string? NativeSeedInput = null);",
                  "F3mWalletArm[] Arms, string? NativeSeedInput = null, F3mWalletArm[]? Medium = null);")
    code = change(code, "        var wallets = new List<Wallet>();", '''        var requested = manifest.Medium ?? Array.Empty<F3mWalletArm>();
        var birth = new DateTime(manifest.Start, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        var evidence = requested.Length == 0 ? null : new F3mWalletEvidence(birth);
        if (evidence != null) ValidateGrid(manifest, requested);

        var wallets = new List<Wallet>();''')
    code = change(code, "var wallet = Prepare(manifest, manifest.Arms[i], output, i, xau, eur, btc, tapes);",
                  '''var arm = manifest.Arms[i];
            var callback = evidence?.Receive(Mode(arm), Capital(arm), Cost(arm));
            var wallet = Prepare(manifest, arm, output, i, xau, eur, btc, tapes, callback);''')
    code = change(code, '''        long frames = 0;
        while (queue.TryDequeue(out var wallet, out _))
        {
            wallet.Advance();
            wallet.Schedule(queue);
            frames++;
        }
        foreach (var wallet in wallets) wallet.Finish(output);''', '''        var medium = new PriorityQueue<Wallet, (DateTime, int)>();
        var mainWallets = new List<Wallet>();
        foreach (var arm in requested)
        {
            var wallet = Prepare(manifest, arm, output, mainWallets.Count, xau, eur, btc, tapes, medium: evidence);
            wallet.Schedule(medium);
            mainWallets.Add(wallet);
        }

        long frames = 0, mediumFrames = 0;
        while (queue.Count > 0 || medium.Count > 0)
        {
            if (medium.TryPeek(out var next, out var mainTime) &&
                (!queue.TryPeek(out _, out var shadowTime) || mainTime.Item1 <= shadowTime.Item1))
            {
                medium.Dequeue();
                evidence!.Certify(mainTime.Item1);
                next.Advance();
                next.Schedule(medium);
                mediumFrames++;
            }
            else
            {
                var shadow = queue.Dequeue();
                shadow.Advance();
                shadow.Schedule(queue);
                frames++;
            }
        }
        if (evidence != null)
        {
            var end = new[] { xau.Rows[^1].At, eur.Rows[^1].At, btc.Rows[^1].At }.Min().AddMinutes(1);
            var annual = new DateTime(manifest.End + 1, 1, 1, 0, 0, 0, DateTimeKind.Utc);
            evidence.Certify(end < annual ? end : annual);
            evidence.WriteAudit(Path.Combine(output, "medium-evidence.json"));
            Console.WriteLine($"HISTORICAL_MEDIUM_FRAMES {mediumFrames}");
        }
        foreach (var wallet in wallets) wallet.Finish(output);
        foreach (var wallet in mainWallets) wallet.Finish(output);''')
    code = change(code, "            var result = simulation.FinalizeReplay();",
                  "            simulation.FinishWalletEvidence();\n            var result = simulation.FinalizeReplay();")
    code = change(code, "    static Dictionary<string, string?> CommonSettings", '''    static string Mode(F3mWalletArm arm) => arm.Id.Split('-')[0];
    static int Capital(F3mWalletArm arm) => int.Parse(arm.Settings.GetValueOrDefault("CP220F4_SHADOW_CAPITAL") ?? "100", CultureInfo.InvariantCulture);
    static int Cost(F3mWalletArm arm) => int.Parse(arm.Settings["RESEARCH_COST"]!, CultureInfo.InvariantCulture);

    static void ValidateGrid(F3mWalletManifest manifest, F3mWalletArm[] medium)
    {
        var expected = (from mode in F3mShadowBook.Modes from capital in F3mWalletEvidence.Capitals
            from cost in new[] { 1, 2 } select (mode, capital, cost)).ToHashSet();
        if (manifest.NativeSeedInput == null || manifest.Arms.Length != expected.Count ||
            !expected.SetEquals(manifest.Arms.Select(a => (Mode(a), Capital(a), Cost(a)))))
            throw new InvalidDataException("Medium requires all 18 native shadow arms");
        if (medium.Length != 2 || medium.Any(a => Mode(a) != "Medium" || Capital(a) != 100)
            || !new[] { 1, 2 }.ToHashSet().SetEquals(medium.Select(Cost))
            || medium.Select(a => a.Id).Distinct(StringComparer.Ordinal).Count() != medium.Length)
            throw new InvalidDataException("Medium requires a separate $100 replay for each cost");
    }

    static Dictionary<string, string?> CommonSettings''')
    code = change(code, "Data xau, Data eur, Data btc, MarketTapes tapes)",
                  "Data xau, Data eur, Data btc, MarketTapes tapes, Action<DateTime, string, double>? callback = null,\n"
                  "        F3mWalletEvidence? medium = null)")
    code = change(code, '|| arm.Settings.GetValueOrDefault("CP220F4_REFERENCE_ONLY") != "1"',
                  '|| (medium == null && arm.Settings.GetValueOrDefault("CP220F4_REFERENCE_ONLY") != "1")')
    code = change(code, "btc, btcTape, tapes.Seeds);", "btc, btcTape, tapes.Seeds, medium?.NewMedium(), callback);")
    path.write_text(code)
    shutil.copyfile(Path(__file__).with_name("F3mWalletEvidence.cs"), native / "F3mWalletEvidence.cs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
