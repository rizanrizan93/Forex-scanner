# Combination 9800–9820 research checkpoint

Parent: 1660d02c8181e4192ad03424ebbc3671dbbd7cf2 (V0.2/9710).
Research only. Never deploy this branch or replace the Frozen V1 LIVE instance.

The new experiments combine 8952, 9300, 9301, 9400, 9600 and 9602 admission arms (original risk and capped 4% alternatives) with modules 10 and 11 (9710 failed opening-range breakout, 9711 opening-range sweep).
Signal tapes and synthetic shadow exits retain their historical lineage. Shadow outcomes are released only after the latest exit across all four scenario paths, strictly before the next signal. Stable ties use original event ordinal.

Reproduction starts from the private Phase10M/V0.2 checkpoint inputs, with exact hashes recorded in the audit. The companion archive contains executable research scripts, candidate tapes, profiles, grid arrays, and actual native receipts. It is not uploaded as a GitHub binary. No raw private market prices in the new archive.

Run sequence:
1. Restore original Phase A inputs, 8952 bank, native runner and 9710/9711 tape.
2. Execute phase10m_alpha_combo9800_original.py (original screening and exact exported candidates).
3. Execute phase10m_combo_frontier.py.
4. Validate stable shadow ordering against frozen decision vectors using phase10m_combo_causal_stable.py.
5. Execute phase10m_exit_combo9900.py.
6. Execute phase10m_reserve9820.py.
7. Run run_buffer_phase_a.sh against the candidate profile directories, with RESEARCH_PATH=A/B and cost 1/2.
8. Audit receipts with phase10m_combo_audit.py.

Important: 9810 and 9820 are retrospective frontier candidates, not independent walk-forward results. Precomputed admission tapes are not proof of an integrated real-time raw-price adaptive engine. The new financial replay is synthetic M1, not actual broker ticks; the VPS and existing V0.2 cBot have not been changed.
