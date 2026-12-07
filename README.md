# TicketHub — Ticket Sales & Event Booking System

A full-stack, role-based ticket sales and event booking platform built with **Django 5 + Django REST Framework**, **PostgreSQL 16**, and **React + TypeScript + Tailwind CSS (Vite)**.

---

## Quick Start (Docker Compose)

1. **Clone and configure environment variables:**
   ```bash
   cp .env.example .env
   ```

2. **Start all services (PostgreSQL 16, Django backend, Vite frontend):**
   ```bash
   docker compose up --build
   ```
   The backend entrypoint automatically runs `python manage.py migrate --noinput` before starting the server.

3. **Load demo data (creates all 5 roles, events, ticket tiers, bookings, POS sales, and payouts):**
   ```bash
   docker compose exec backend python manage.py seed_demo
   ```

4. **Create an additional admin user (optional):**
   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```
   (`UserManager.create_superuser` automatically assigns `role="admin"`.)

5. **Access URLs:**
   - **Frontend:** http://localhost:5173
   - **Backend API:** http://localhost:8000/api/
   - **Swagger / OpenAPI Docs:** http://localhost:8000/api/docs/
   - **Django Admin:** http://localhost:8000/admin/

---

## Demo Credentials (`seed_demo`)

| Role | Email | Password | Notes |
|---|---|---|---|
| **Admin** | `admin@ticketing.test` | `AdminPass123!` | Full platform access |
| **Organizer 1 (Approved)** | `org1@ticketing.test` | `OrgPass123!` | Addis Live Events |
| **Organizer 2 (Approved)** | `org2@ticketing.test` | `OrgPass123!` | Tech Summit Ethiopia |
| **Organizer (Pending)** | `pending@ticketing.test` | `OrgPass123!` | Blocked (403) until approved |
| **Attendee 1** | `attendee1@ticketing.test` | `AttendeePass123!` | Has confirmed booking & tickets |
| **Attendee 2** | `attendee2@ticketing.test` | `AttendeePass123!` | Has confirmed booking & tickets |
| **POS Staff 1** | `pos1@ticketing.test` | `StaffPass123!` | Assigned to Org 1 events |
| **Scanner Staff 1** | `scanner1@ticketing.test` | `StaffPass123!` | Assigned to Org 1 event 1 |
| **POS Staff 2** | `pos2@ticketing.test` | `StaffPass123!` | Assigned to Org 2 event 3 |
| **Scanner Staff 2** | `scanner2@ticketing.test` | `StaffPass123!` | Assigned to Org 2 event 3 |

---

## Running Tests

### Backend (pytest + PostgreSQL)
Run inside Docker against PostgreSQL 16 (required for concurrency tests):
```bash
docker compose exec backend pytest -v
```
*(Local quick check with SQLite skips threaded concurrency tests: `DB_ENGINE=sqlite pytest -v`.)*

### Frontend (Vitest + React Testing Library)
```bash
docker compose exec frontend npm test
```
Or locally inside `frontend/`:
```bash
npm test
npm run build
```

---

## Architecture Overview

- **Backend (`backend/`)**
  - `config/`: Django settings, JWT auth (`simplejwt` + token blacklist), `drf-spectacular` OpenAPI schema, custom exception handler (`{"error": {"code", "message", "details"}}`).
  - `apps/common/`: Custom `ConflictError` (409), uniform exception handler, and DRF role permissions (`IsAdminRole`, `IsApprovedOrganizer`, `IsAttendee`, `IsPOS`, `IsScanner`).
  - `apps/accounts/`: Custom `User` model (`email` login, `role`, `created_by`), `OrganizerProfile` approval workflow, staff management & event assignment.
  - `apps/events/`: `Event`, `TicketType`, `StaffAssignment` with DB check constraints (`end_time > start_time`, `sold_count <= total_quantity`, `price >= 0`, `max_per_purchase >= 1`, `sale_end > sale_start`).
  - `apps/sales/`: Online bookings, simulated online payments, POS cash sales, QR ticket issuance (`qrcode[pil]`), and atomic check-in validation.
  - `apps/finance/`: `PlatformSettings`, `PayoutAccount`, `PayoutRequest`, and append-only `FinancialTransaction` ledger + organizer/admin dashboards.
- **Frontend (`frontend/`)**
  - Strict TypeScript (`noImplicitAny`, zero `any` types), Axios client with JWT bearer interceptor, `AuthContext`, `ProtectedRoute`, and role-specific portals.

---

## Database Design & Concurrency Safety

### Key Tables & Relationships
- `accounts.User` (1) — (1) `accounts.OrganizerProfile`
- `accounts.User` (1) — (N) `events.Event` (`organizer`)
- `events.Event` (1) — (N) `events.TicketType`
- `events.Event` (N) — (M) `accounts.User` via `events.StaffAssignment` (`unique_event_staff_assignment`)
- `sales.Booking` (1) — (N) `sales.BookingItem` — (N) `sales.Ticket`
- `sales.Booking` (1) — (N) `sales.Payment` (`unique_pending_payment_per_booking` partial unique constraint)
- `sales.Ticket` (1) — (1) `sales.CheckIn` (`OneToOneField` prevents double check-in at DB level)
- `finance.FinancialTransaction`: Append-only ledger with `transaction_type` in `{SALE, PLATFORM_FEE, PAYOUT}` and partial unique constraints `(booking, transaction_type)` and `(payout_request, transaction_type)`.

### Why an Append-Only Ledger?
Instead of storing a mutable `balance` column on `User`, every confirmed sale writes immutable `SALE` and `PLATFORM_FEE` rows, and every approved payout writes an immutable `PAYOUT` row. Organizer balance is always derived via DB aggregates:
`available = SUM(SALE) - SUM(PLATFORM_FEE) - SUM(PAYOUT) - SUM(pending PayoutRequest)`.
Rejected payouts write no ledger row and automatically release their pending reservation.

### Race-Condition Protection
- **Inventory Reservation (`create_online_booking`, `create_pos_sale`)**: Runs in `transaction.atomic()`, locks involved `TicketType` rows with `select_for_update().order_by("id")` (deterministic lock ordering prevents deadlocks), validates window & remaining count, and increments `sold_count`.
- **Payment Simulation (`simulate_online_payment`)**: Locks `Payment` and `Booking` with `select_for_update()`. Rejects non-pending payments with `409 Conflict`. Failed payments release `sold_count` in deterministic ID order.
- **Ticket Check-In (`validate_ticket_scan`)**: Locks `Ticket` with `select_for_update()`, verifies scanner assignment & event/ticket status, creates `CheckIn` (catching `IntegrityError` on the `OneToOneField` as a second safety net), and marks ticket `used`.
- **Payout Requests (`create_payout_request`)**: Locks the organizer `User` row with `select_for_update()` before recomputing available balance and creating `PayoutRequest(pending)`.

---

## Design Decisions & Known Limitations

- **Logout**: Uses `rest_framework_simplejwt.token_blacklist` to blacklist the refresh token server-side on `POST /api/auth/logout/`, while the frontend clears both tokens from `localStorage`.
- **Failed Online Payments**: Marked `booking.status = "failed"` and immediately release reserved `TicketType.sold_count`; attendees create a new booking to retry.
- **QR Code Privacy**: `GET /api/tickets/{id}/qr.png` encodes *only* `Ticket.qr_token` (no PII, prices, or payment details).
- **Known Limitations**:
  - Camera-based QR scanning is not implemented in the browser UI; scanners enter or paste `qr_token` / `ticket_number` into the input field.
  - Event image upload is supported by the backend (`ImageField`) but omitted from the frontend create-event modal for brevity.
  - Concurrency tests require PostgreSQL (`select_for_update`) and are skipped when `DB_ENGINE=sqlite` is used.
