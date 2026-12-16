# F4S versus F3: gains that survive the risk gates

Joined all 30 archived F3 rolling outcomes to the [30 F4S rolling outcomes](https://github.com/rizanrizan93/Forex-scanner/blob/f0ea78ffd649ec7135e769176269145537380b9f/research/cp212_multi_expert/CP220F4C_HISTORICAL_PILOT_20261216/F4S_MATRIX_RESULTS.json) on start and cost. Applied DD <60% and margin ≤50% to each native arm, then required both costs to show strictly greater ending balance. Separate 10 full five-year starts from five partial starts. F3 and F4S use their own historical protocols; this ranks observed runs, not a single-factor replay, out-of-sample test, or live qualification.

- **Full:** only 2021 beats F3 at both costs, but fails the DD gate. The 2018 2× arm alone beats F3 and passes risk; its 1× ending balance is lower. No full start has both-cost superiority and risk pass.
- **Partial:** 2023 and 2025 beat F3 on both costs; only 2025 passes both risk gates. The 2025 F4S balances $121.17 / $117.47 are also below the separately archived [G standalone controls](https://github.com/rizanrizan93/Forex-scanner/blob/f0ea78ffd649ec7135e769176269145537380b9f/research/cp212_multi_expert/CP220F4C_HISTORICAL_PILOT_20261216/F4R_START_HERE.md) $185.20 / $150.17, which passed both risk gates. Treat the latter as a diagnostic comparison, not an isolated G-versus-F4S ablation.
- F3 remains the strongest **verified full-coverage research baseline** in this comparison. F4A+B remains the more balanced 2023–2024 adaptive pilot; [official selection](https://github.com/rizanrizan93/Forex-scanner/blob/f0ea78ffd649ec7135e769176269145537380b9f/research/cp212_multi_expert/CP220F4C_HISTORICAL_PILOT_20261216/ENGINE_SELECTION_20261217.md) distinguishes these. None is qualified for LIVE. F4S continuous 2× already breached DD; the missing continuous 1× receipt cannot reverse that paired qualification result. Preserve/recover it for completeness, but don't recreate completed arms or give it priority over a coherent new candidate.

```json
[
  {
    "kind": "full",
    "rows": 10,
    "dominant": [
      2021
    ],
    "dominantAndRisk": [],
    "winsPassingRisk": [
      [
        2018,
        2,
        4.034389960151067
      ]
    ],
    "winsFailingRisk": [
      [
        2020,
        2,
        45.20630716478747
      ],
      [
        2021,
        1,
        26.39139901962218
      ],
      [
        2021,
        2,
        40.0945492994851
      ]
    ],
    "candidateRiskPairs": [
      2015,
      2016,
      2017,
      2018
    ],
    "referenceRiskPairs": [
      2012,
      2013,
      2014,
      2015,
      2016,
      2017,
      2018,
      2019
    ]
  },
  {
    "kind": "partial",
    "rows": 5,
    "dominant": [
      2023,
      2025
    ],
    "dominantAndRisk": [
      2025
    ],
    "winsPassingRisk": [
      [
        2025,
        1,
        1.3728555639636948
      ],
      [
        2025,
        2,
        1.4766880960630975
      ]
    ],
    "winsFailingRisk": [
      [
        2022,
        1,
        1.116116910247457
      ],
      [
        2023,
        1,
        218.31975509131192
      ],
      [
        2023,
        2,
        167.16782342837595
      ],
      [
        2024,
        1,
        4.693458543363727
      ]
    ],
    "candidateRiskPairs": [
      2025,
      2026
    ],
    "referenceRiskPairs": [
      2023,
      2024,
      2025,
      2026
    ]
  }
]
```
