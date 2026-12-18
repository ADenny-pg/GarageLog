# Garage Log API

Django + Django REST Framework backend for Garage Log, a car maintenance tracker
(cars, service records, reminders, spending reports). Token-authenticated JSON API
under `/project/api/`, plus the original server-rendered web app under `/project/`.

## Run locally

    python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed_service_types
    python manage.py runserver

With no environment variables it uses SQLite and local file storage.

## Deploy (all free tiers)

1. **Database: Neon.** Create a free project and copy the connection string (`postgresql://...?sslmode=require`).
2. **Photos: Cloudinary.** Create a free account and copy the `CLOUDINARY_URL` from the dashboard.
3. **Server: Render.** New Blueprint (or Web Service) from this GitHub repo. Set:
   - `DATABASE_URL` = the Neon string
   - `CLOUDINARY_URL` = the Cloudinary value
   - `CORS_ALLOWED_ORIGINS` = your front end address, e.g. `https://garage-log.vercel.app`
   - `SECRET_KEY` and `DEBUG=0` are set by `render.yaml`.
4. Open the Render URL. `/` should show `{"status": "ok"}`.

Render's free web service sleeps after 15 minutes idle and takes about a minute to wake,
so have the front end show a "waking up the server" message on slow first requests.

## API overview

All endpoints except signup and login need the header `Authorization: Token <key>`.

| Endpoint | Purpose |
| --- | --- |
| `POST /project/api/signup/`, `login/`, `logout/`, `GET me/` | accounts and tokens |
| `/project/api/cars/` (+ `POST cars/<id>/mileage/`) | cars, with photo upload |
| `/project/api/records/` | service records; filters `q, car, service_type, date_from, date_to, min_cost, max_cost, page` |
| `/project/api/reminders/` | reminders with computed overdue / due soon / OK status |
| `GET /project/api/service-types/` | maintenance types |
| `GET /project/api/dashboard/`, `GET /project/api/report/` | home page data and chart data |
