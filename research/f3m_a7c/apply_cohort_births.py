#!/usr/bin/env python3
"""Enable supplemental native cohorts with independent chronological birthdays."""
import argparse
from pathlib import Path

from apply_a7c import change


def apply(root):
    native = root / "native_replay"
    p = native / "F3mHistoricalWallets.cs"
    code = change(p.read_text(), "string?> Settings);", "string?> Settings, int? BirthYear = null);")
    code = change(code, "var evidence = requested.Length == 0 ? null : new F3mWalletEvidence(birth);",
                  '''var evidence = requested.Length == 0 ? null : new F3mWalletEvidence(birth,
            manifest.Arms.Select(arm => (Birth(arm, manifest.Start), Capital(arm))));''')
    code = change(code, "evidence?.Receive(Mode(arm), Capital(arm), Cost(arm));",
                  "evidence?.Receive(Mode(arm), Capital(arm), Cost(arm), Birth(arm, manifest.Start));")
    code = change(code, "    static int Cost(F3mWalletArm arm)", '''    static DateTime Birth(F3mWalletArm arm, int start) =>
        new(arm.BirthYear ?? start, 1, 1, 0, 0, 0, DateTimeKind.Utc);
    static int Cost(F3mWalletArm arm)''')
    code = change(code, '''        var expected = (from mode in F3mShadowBook.Modes from capital in F3mWalletEvidence.Capitals
            from cost in new[] { 1, 2 } select (mode, capital, cost)).ToHashSet();
        if (manifest.NativeSeedInput == null || manifest.Arms.Length != expected.Count ||
            !expected.SetEquals(manifest.Arms.Select(a => (Mode(a), Capital(a), Cost(a)))))
            throw new InvalidDataException("Medium requires all 18 native shadow arms");''', '''        if (manifest.NativeSeedInput == null || !manifest.Arms.Any(a => (a.BirthYear ?? manifest.Start) == manifest.Start))
            throw new InvalidDataException("Medium requires its native primary cohort");
        foreach (var cohort in manifest.Arms.GroupBy(a => a.BirthYear ?? manifest.Start))
        {
            var capitals = cohort.Key == manifest.Start ? F3mWalletEvidence.Capitals
                : cohort.Select(Capital).Distinct().ToArray();
            var expected = (from mode in F3mShadowBook.Modes from capital in capitals
                from cost in new[] { 1, 2 } select (mode, capital, cost)).ToHashSet();
            if (cohort.Key > manifest.End || capitals.Except(F3mWalletEvidence.Capitals).Any()
                || cohort.Count() != expected.Count || !expected.SetEquals(cohort.Select(a => (Mode(a), Capital(a), Cost(a)))))
                throw new InvalidDataException("Every native cohort requires an independent donor and cost pair at each capital");
        }''')
    code = change(code, 'if (medium.Length != 2 || medium.Any(a => Mode(a) != "Medium" || Capital(a) != 100)',
                  'if (medium.Length != 2 || medium.Any(a => Mode(a) != "Medium" || Capital(a) != 100 || a.BirthYear != null)')
    code = change(code, "            Period.StartYear = manifest.Start;\n            if (manifest.NativeSeedInput",
                  "            Period.StartYear = manifest.Arms.Min(a => a.BirthYear ?? manifest.Start);\n            if (manifest.NativeSeedInput")
    code = change(code, "seeds.Collect(new DateTime(manifest.Start, 1, 1, 0, 0, 0, DateTimeKind.Utc),",
                  "seeds.Collect(new DateTime(Period.StartYear, 1, 1, 0, 0, 0, DateTimeKind.Utc),")
    code = change(code, "            Period.StartYear = manifest.Start;\n            BtcResearchFilter.Initialize",
                  "            Period.StartYear = arm.BirthYear ?? manifest.Start;\n            BtcResearchFilter.Initialize")
    code = change(code, "if (profile.Year != manifest.Start ||", "if (profile.Year != Period.StartYear ||")
    p.write_text(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)
