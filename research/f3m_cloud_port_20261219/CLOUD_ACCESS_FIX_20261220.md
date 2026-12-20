# F3M v1.0.1 Cloud access correction

The user's actual desktop cTrader New run dialog disabled In the cloud with the explicit reason that the algorithm required full access rights. The v1.0.0 Robot entrypoint incorrectly declared AccessRights.FullAccess. That was a packaging/permission defect, not evidence of a VPS or account connection problem.

v1.0.1 declares AccessRights.None. The cTrader SDK networking interface does not need elevated access. Live persistence remains the VPS WSS journal; profiles are embedded resources and financial warm recovery uses in-memory data. The unused local journal fixture does not run in the Cloud path.

Changes: Robot AccessRights.FullAccess to None; version 1.0.1; explicit permission regression test. Twenty-one integration groups pass both on the ordinary build and on the private Release assembly used for the distributed .algo. Order remains No by default and actual broker callbacks remain available when Yes is selected.

The private compiled .algo contains the private bridge default and must never be committed to this public repository. The public source archive contains only the empty default-token fallback. Source and test outputs are retained here to continue the work.

Installation: update/replace the installed cBot using v1.0.1, then open New run again and choose Cloud. Desktop and phone use the same cTID and Cloud synchronization. Actual UI eligibility on the user's broker client and full Cloud bootstrap still await confirmation. Do not call that verified until observed. Whole-portfolio frozen financial parity remains unproved; this correction addresses the observed access-rights blocker only.

Official references:
- https://help.ctrader.com/ctrader-algo/guides/network-access/
- https://help.ctrader.com/ctrader-algo/documentation/cbots/cloud-requirements/
- https://help.ctrader.com/ctrader-algo/documentation/cloud-features/
