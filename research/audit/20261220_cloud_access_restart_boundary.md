# v1.0.1 Cloud package permissions and restart boundary

Source: commit `12d1a8ce61a36f0aa109c0d5f305a090d515016d` in `research/f3m_cloud_port_20261219`. The SDK entrypoint now declares `AccessRights.None`; the published report passes 21 synthetic integration groups and explicitly says actual broker testing and full historical financial parity are false. This is concrete evidence of the packaging permission correction. No actual user's Cloud UI or new bootstrap was independently observed in this audit.

The [prior read-only run](https://github.com/rizanrizan93/Forex-scanner/actions/runs/50586902627) observed one lease record, no production journal in three snapshots. That run predates the permission correction. It neither proves nor disproves a subsequent v1.0.1 Cloud run.

Source-derived test of selected restart predicates (assume matching account, key, symbols and schema unless noted):
| Scenario | Expected path |
|---|---|
| Same build and mode | `RESTORE` |
| New build and same mode | `JOURNAL_CONFIGURATION_OR_BUILD_MISMATCH` |
| New order mode with only paper journal | `NEW_BOOTSTRAP` |
| New order mode with no matching journal and managed positions | `MANAGED_POSITIONS_EXIST_WITHOUT_MATCHING_JOURNAL` |

The namespace includes the Order mode and restoration checks the assembly build ID. Thus a successful paper run does not prove restoration after a build change or validate a separate execution-mode journal. The next acceptance evidence is **same-build, no-order**: observe successful Cloud start, committed bootstrap and Ready, then restart the same instance and confirm the restored sequence and no duplicate events. This test did not launch an instance, modify the journal, contact the broker, or verify financial parity.