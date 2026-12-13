# 🔨 BuildConnect — Surplus Construction Materials Marketplace

> **Academic Project** — Master of Computer Applications (MCA)  
> Built with **Python 3**, **Django 5.2**, **SQLite**, **Bootstrap 5.3**, **Chart.js**, and **Pillow**.

BuildConnect is a full-featured web marketplace where small contractors, homeowners, and builders buy and sell leftover and surplus construction materials (floor/wall tiles, bricks, timber planks, plumbing pipes, electrical fittings, cement bags). It helps prevent material wastage, reduces environmental construction debris, and saves costs for buyers.

---

## 🏗️ System Architecture & Apps

| Django App | Purpose & Features |
|---|---|
| **accounts** | Custom `User` model with `role` (ADMIN, SELLER, CUSTOMER), phone, and locality. Role-based security decorators and user account activation toggle. |
| **materials** | Material listings with 6 categories, conditions (*New*, *Like New*, *Used*, *Damaged but Usable*), unit pricing, multiple photo gallery, location, and side-by-side comparison of up to 3 listings. |
| **offers** | Interactive price negotiation module. Customer submits offer; seller can **Accept**, **Reject**, or **Counter-offer**; customer can accept/reject counter. |
| **reservations** | Stock is reserved against accepted offers. A periodic job releases expired 48-hour reservations. Production uses PostgreSQL row locks. |
| **payments** | Razorpay online checkout and seller-confirmed Cash on Collection. Confirmed payments create transaction records and printable receipts. |
| **notifications** | Real-time in-app notification center with navbar bell badge and unread count context processor. |
| **reviews** | Post-transaction feedback engine (1–5 star ratings). Strictly restricted to 1 review per completed transaction. Admin visibility moderation. |
| **reports** | Executive dashboards for all 3 roles: Chart.js interactive visualizations, stock reports, sales metrics, and CSV data export. |

---

## 👥 Role Permissions Matrix

| Feature | Admin | Seller | Customer |
|---|:---:|:---:|:---:|
| Browse & Search Listings | ✅ | ✅ | ✅ |
| Compare up to 3 Listings | ✅ | ✅ | ✅ |
| Post & Edit Own Listings | ❌ | ✅ | ❌ |
| Submit Price Offers | ❌ | ❌ | ✅ |
| Respond to Offers (Accept / Counter / Reject) | ❌ | ✅ | ❌ |
| Accept / Decline Counter-Offers | ❌ | ❌ | ✅ |
| Reserve Stock at Agreed Price | ❌ | ❌ | ✅ |
| Cancel Unpaid Reservation | ❌ | ❌ | ✅ |
| Razorpay Payment or Cash on Collection Request | ❌ | ❌ | ✅ |
| Confirm Cash Received | ❌ | ✅ (Own) | ❌ |
| Submit Rating & Review | ❌ | ❌ | ✅ (after purchase) |
| Hide / Moderate Inappropriate Reviews | ✅ | ❌ | ❌ |
| Manage Categories CRUD | ✅ | ❌ | ❌ |
| Activate / Deactivate User Accounts | ✅ | ❌ | ❌ |
| Executive Dashboards & CSV Reports | ✅ (All) | ✅ (Own) | ✅ (Own) |

---

## 🔑 Evaluation & Viva Test Credentials

Use these accounts in a local demo database only. The seed command creates the demo accounts with these passwords.

| Role | Username | Password | Locality / Details |
|---|---|---|---|
| **ADMIN** | `admin` | `admin123` | Central Connaught Place, New Delhi |
| **SELLER** | `seller1` | `seller123` | Sector 14, Gurugram (6 active listings) |
| **SELLER** | `seller2` | `seller123` | Whitefield, Bangalore (9 active listings) |
| **CUSTOMER** | `customer1` | `cust123` | Indiranagar, Bangalore (1 completed order) |
| **CUSTOMER** | `customer2` | `cust123` | Rohini Sector 7, Delhi (1 active counter-offer) |
| **CUSTOMER** | `customer3` | `cust123` | Andheri West, Mumbai (1 pending offer) |

---

## 🚀 Setup & Execution Guide

### 1. Prerequisites
- Python 3.10+ installed
- Terminal / PowerShell

### 2. Navigate to Project Directory
```powershell
cd "path\to\Build connect"
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Apply Database Migrations
```powershell
python manage.py migrate
```

### 5. Seed Test Data (1 Admin, 2 Sellers, 3 Customers, 6 Categories, 15 Listings, Offers)
```powershell
python manage.py seed_data
```

### 6. Run One Local Expiry Pass
```powershell
python manage.py expire_reservations
```

### 7. Run the Full Test Suite
```powershell
python manage.py test --noinput
```

### 8. Start Local Development Server
```powershell
python manage.py runserver
```
Visit **http://127.0.0.1:8000/** in your web browser.

---


## Razorpay test mode

1. Copy `.env.example` to `.env` and enter your Razorpay test key ID and secret. Keep credentials in the environment.
2. In the Razorpay Test Mode dashboard, enable automatic capture and configure a `payment.captured` webhook to the app's HTTPS endpoint at `/payments/razorpay/webhook/`. Use the same distinct webhook secret in the dashboard and `RAZORPAY_WEBHOOK_SECRET`. A localhost address works for the browser flow. The webhook needs an HTTPS endpoint that Razorpay can reach.
3. Use a test customer to accept an offer and reserve stock. Retry checkout and check that the order ID stays the same. Complete a test payment, then repeat using the webhook to reconcile a capture after closing the browser.

A capture fulfils an active, unexpired reservation when its order, amount and currency match. A capture that cannot be applied is recorded under **Refund reviews** in Django admin. Refund the flagged capture via Razorpay, then record the refund reference on the review. This includes captures received after stock has expired or been released. Review open refund records as part of payment operations. When a customer chooses Cash on Collection, the seller opens the reservation and selects **Confirm cash received** after collecting payment.

## Production setup

- Start with a separate PostgreSQL database. Set `DJANGO_SETTINGS_MODULE=buildconnect.production` in the application environment and configure the secret, allowed hosts, PostgreSQL connection, and upload directory listed in `.env.example`. Run `python manage.py migrate` and create production admin accounts through `python manage.py createsuperuser`. Use an unseeded database and a separate upload directory.
- Run `python manage.py collectstatic --noinput`. Serve `/static/` from `DJANGO_STATIC_ROOT` and `/media/` from the separate persistent `DJANGO_MEDIA_ROOT` using your reverse proxy or asset hosting. Keep uploaded files non-executable. If a trusted proxy terminates HTTPS, configure it to overwrite `X-Forwarded-Proto` and set `DJANGO_TRUST_HTTPS_PROXY=True`.
- Install the two files in `deploy/` under `/etc/systemd/system/`. Adjust the service user, app and virtual environment paths, and environment file to match the deployment. Run `sudo systemctl enable --now buildconnect-expire.timer` and verify it with `systemctl list-timers buildconnect-expire.timer`. On a platform without systemd, run `python manage.py expire_reservations` every five minutes through its scheduler using the same production environment.
- Run `python manage.py check --deploy` in the production environment. To exercise the concurrent stock test, set `DJANGO_DATABASE=postgresql` and configure `POSTGRES_*` for a disposable PostgreSQL instance with test database creation permission. Then run `python manage.py test --noinput` with `buildconnect.settings`.

## 🧪 Automated Unit Test Coverage

- **`accounts.tests.RolePermissionTests`**: Verifies role decorators (`@seller_required`, `@customer_required`, `@admin_required`), 403 authorization enforcement, and login redirects.
- **`materials.tests.MaterialModelTests`**: Verifies dynamic `available_qty = quantity - reserved_qty - sold_qty` logic across stock changes.
- **`offers.tests.OfferNegotiationTests`**: Tests customer offer submission, seller accept/reject/counter flow, and customer counter acceptance.
- **`reservations.tests.ReservationStockTests`**: Verifies atomic transaction stock locking, over-reservation prevention, reservation cancellation stock release, and 48-hour expiration via management command.

---

## 📂 Project Directory Structure

```
Build connect/
├── manage.py
├── requirements.txt
├── README.md
├── buildconnect/
│   ├── settings.py           # Apps, media, auth configuration
│   ├── urls.py               # Master URL routing and 403/404 handlers
│   └── wsgi.py
├── accounts/
│   ├── models.py             # User (AbstractUser) with role, phone, locality
│   ├── decorators.py         # @role_required, @seller_required, @customer_required, @admin_required
│   ├── views.py              # Auth, profile, user activation toggle
│   ├── management/commands/seed_data.py # Comprehensive DB seeder
│   └── tests.py
├── materials/
│   ├── models.py             # Category, Material, MaterialImage
│   ├── views.py              # List, detail, compare, seller CRUD, admin categories
│   └── tests.py
├── offers/
│   ├── models.py             # Offer (PENDING, COUNTERED, ACCEPTED, REJECTED, EXPIRED)
│   ├── views.py              # Submit, respond, counter negotiation flow
│   └── tests.py
├── reservations/
│   ├── models.py             # Reservation (ACTIVE, COMPLETED, CANCELLED, EXPIRED)
│   ├── views.py              # Atomic reservation creation and cancellation
│   ├── management/commands/expire_reservations.py # 48-hour expiration task
│   └── tests.py
├── payments/
│   ├── models.py             # Payment, Transaction
│   └── views.py              # Razorpay checkout, cash confirmation, and receipts
├── notifications/
│   ├── models.py             # In-app notifications
│   ├── utils.py              # send_notification helper
│   └── context_processors.py # Navbar unread badge counter
├── reviews/
│   ├── models.py             # Review (1-5 star ratings, 1 per transaction)
│   └── views.py              # Feedback submission & admin moderation
├── reports/
│   ├── views.py              # Executive dashboards & CSV export
│   └── utils.py              # export_csv response builder
├── static/
│   └── css/style.css         # Construction safety orange & charcoal stylesheet
└── templates/
    ├── base.html             # Shared layout with dynamic role-based navbar
    ├── 403.html              # Friendly access denied error page
    ├── 404.html              # Friendly not found error page
    ├── accounts/
    ├── materials/
    ├── offers/
    ├── reservations/
    ├── payments/
    ├── notifications/
    ├── reviews/
    └── reports/
```
#   B u i l d C o n n e c t  
 