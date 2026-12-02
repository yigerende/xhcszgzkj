# R&D archive creation and model-owned navigation

Delivered 2026-11-10. Configuration-only R&D business behavior; reusable engine extensions contain no R&D-ID branches.

Project initiation V7 creates the project and selected task rows in archive.after. Request/project V5, task V4, score/validation V3 preserve prior releases. CREATION_ACTION blocks direct project/task creation; REFERENCE_GUARD requires archived approval. Subtable selection enforces one row per chosen option. CREATE_BUNDLE oncePerRecord uses the locked source record and prior successful action evidence, preventing repeated creation across separate workflow nodes. Failures roll back the complete archive transaction.

Model navigation uses versioned model_view_navigation (V52), independently saved through audited APIs. MODEL mode checks an authorized model entry, model read, optional view permission and existing row/field scopes. Existing R&D view grants were conservatively copied with ancestor role intersections. Hidden duplicate menus remain for compatibility; the old global menu becomes a restricted source directory. Default tab counts disabled. No cross-request authorization cache.

The current source dependencies and applicable portal schema versions were updated alongside the five model releases. Work hours, acceptance, points and customer validation continue using the same authoritative business records. CEO revenue-accounting widget was subsequently reordered directly above customer adoption on both PC and H5, via a second audited configuration publication (CEO V24).

Validation: 50 backend tests; five app typechecks/builds; 84 unique checks in checks.json (reruns retained) plus 4 separate-node idempotency checks; 21 browser checks. Full valid direct-create payloads return403, legacy creation versions409, unauthorized/disabled tabs deny all endpoints, stale nav saves409. Verified 1project/2tasks, approval-time selection to1task, rejected/withdrawn no creation, failed task validation rolls back project, then successful retry. Confirmed2.5hours/10points were isolated fixtures, not company data. Browser checks cover desktop/H5 form selection, routing/back, admin tab configuration, real390px mobile layout, direct-link guard and CEO order.

Temporary models/flow/business records were registered by exact IDs and cleaned with FixtureCleanup; temporary users disabled. Final evidence confirms0activeRDARCHIVErecords,0pendinginitiationruns,90formalR&Ddictionaryrecords. Real staff/CRM records were not modified. Source form history and audit retained. No production-load or real-device-camera signoff in this batch.

Full backup (~75MB) and pg_restore-list/hash verification, before snapshots and version-guarded install receipts are private under .local/model-view-tabs-20261110. Backup listing verification is not a full restore drill. Legacy approvals/releases remain immutable. Kingdee/Feishu/payroll allocation remain disconnected; no claim of completed financial ROI.
