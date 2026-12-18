# SynSport Sprint 2 — Test Execution Summary & Defect Log

- **Course**: SCSE2243 – Application Development 1
- **Sprint**: Sprint 2 (2026-12-07 to 2026-12-20)
- **Author**: Huang Xinyi (A24CS4051) — UI/UX Designer & Testing Coordinator
- **Last Updated**: 2026-12-19

---

## 1. Test Execution Overview

This report tracks the current testing progress for Sprint 2 features and regression checks on existing backend modules.

| Module / Test Suite | Test Reference | Status | Notes |
| :--- | :--- | :--- | :--- |
| Support Tickets API | `tests/test_tickets.py` | Ready / Updated | Fixed import path after `backend/accounts/` refactor |
| Profile Avatar & Contact Privacy | `tests/test_profile_media.py` | Ready | Covers 256x256 JPG checks, privacy, and contact toggles |
| PB05 Matching, RSVP & Waitlist | `docs/SPRINT2_PB05_TEST_CASES.md` | Pending Integration | 13 test cases ready; waiting for PB05 backend routes in `main` |
| PB06 Session Group Chat | `docs/SPRINT2_PB06_TEST_CASES.md` | Pending Integration | 10 test cases ready; waiting for PB06 backend routes in `main` |
| UI Assets & Repo Hygiene Check | Manual Walkthrough | Completed (Issues Found) | Found unused template icons and tracked build/cache files |

---

## 2. Defect Log

| Defect ID | Area | Severity | Description | Status |
| :--- | :--- | :--- | :--- | :--- |
| **DEF-01** | Backend Tests | Medium | Moving `security.py` into `backend/accounts/` broke old `from backend.security` imports in new unit test files. | **Fixed** (updated to `backend.accounts.security`) |
| **DEF-02** | Frontend / UI | Low | Old template files (`campuspulse.svg`, `synpoll-logo.png`, `synpoll-auth.svg`, `google-sign-in.png`) are still present inside `frontend/dist/`. They do not match the SynSport brand. | **Open** |
| **DEF-03** | Repository / Build | Low | Generated folders (`frontend/dist/` and `backend/__pycache__/`) were uploaded to `main`. Keeping build and cache files in Git can cause merge conflicts later. | **Open** |
| **DEF-04** | Backend Code | Low | `project_access()` in `backend/accounts/security.py` queries a `projects` table that does not exist in the current database schema. | **Open** |

---

## 3. Integration Watchlist (For Final Check)

Before closing Sprint 2 on 2026-12-20, the following points need verification once PB05 and PB06 endpoints are merged:

1. **Database Table Check**: Ensure any new tables for RSVP, waitlist, or group chat are registered in `app.py` and updated in `tests/test_auth_portal.py`.
2. **Calendar & Stats Filtering**: Confirm that `pending` and `rejected` join requests are not counted in confirmed calendar items or attendance stats.
3. **Chat Permission Enforcement**: Verify that non-participants and waitlisted students receive `403` or `404` when calling group chat endpoints directly.
