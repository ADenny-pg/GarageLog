# Garage Log API

The Django REST Framework backend for **Garage Log**, a car maintenance tracker. It stores cars, service records, and reminders, works out what's overdue, and serves the data to the React front end.

- **Live app:** https://garage-log-web-mui.vercel.app/
- **Front end repo:** https://github.com/YOUR_USERNAME/YOUR_FRONTEND_REPO
- **API health check:** https://garage-log-api-nxj8.onrender.com/

> Hosted on a free tier that sleeps after 15 minutes idle, so the first request can take 30 seconds or more.

## Stack

Django 5, Django REST Framework (token authentication), PostgreSQL on Neon (SQLite locally), Cloudinary for photo and receipt storage, WhiteNoise and Gunicorn, hosted on Render.

## Data model

```mermaid
erDiagram
  USER ||--o| OWNER : "logs in as"
  OWNER ||--o{ CAR : owns
  CAR ||--o{ SERVICE_RECORD : has
  CAR ||--o{ REMINDER : has
  SERVICE_TYPE ||--o{ SERVICE_RECORD : categorizes
  SERVICE_TYPE ||--o{ REMINDER : categorizes
```

- `ServiceRecord` protects its `ServiceType` (`on_delete=PROTECT`) so history can't be lost when a type is removed.
- Deleting a car deletes its records and reminders.

## How reminders work

For each reminder, the API finds the car's most recent service of that type and adds the interval:

- **Due mileage** = last service mileage + interval in miles
- **Due date** = last service date + interval in months

The status is then:

| Status | When |
| --- | --- |
| Overdue | the car's mileage has reached the due mileage, or today is on or after the due date |
| Due soon | within 500 miles or 30 days of either |
| OK | neither is close |
| No history | the car has no service of that type yet |

## Security and data isolation

- Token authentication on every endpoint except signup and login. Logging out deletes the token.
- Every queryset is scoped to the logged-in owner, and any car id in a request must belong to that owner, so one account can't read or change another's data.
- Signup runs Django's password validators.

## Endpoints

All under `/project/api/`. Send `Authorization: Token <key>` except on signup and login.

| Endpoint | Purpose |
| --- | --- |
| `POST signup/`, `POST login/`, `POST logout/`, `GET me/` | accounts and tokens |
| `cars/` (`GET` one car includes reminders, recent services, total spent) | cars, with photo upload (multipart) |
| `POST cars/<id>/mileage/` | update the odometer; rejects a lower reading |
| `records/` | service records. Filters: `q`, `car`, `service_type`, `date_from`, `date_to`, `min_cost`, `max_cost`, `page`. Response includes `total_cost` for the filtered set. 10 per page |
| `reminders/` | reminders, each with computed `status_info` |
| `GET service-types/` | maintenance types |
| `GET dashboard/` | stats, reminders sorted by urgency, cars, recent services |
| `GET report/` | spending by category and month, cost per mile |

The project also includes the original server-rendered web app at `/project/` (Django templates).

## Run it locally

```bash
git clone https://github.com/ADenny-pg/GarageLog.git
cd GarageLog
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_service_types      # adds 14 common maintenance types
python manage.py runserver
```

With no environment variables it uses SQLite and local file storage. The default CORS setting allows the front end at `http://localhost:5173`.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Django secret key (required in production) |
| `DEBUG` | set to `0` in production |
| `DATABASE_URL` | PostgreSQL connection string (Neon) |
| `CLOUDINARY_URL` | enables Cloudinary for uploaded files |
| `CORS_ALLOWED_ORIGINS` | comma-separated front end addresses, no trailing slash |
| `CSRF_TRUSTED_ORIGINS` | optional; only needed for the admin or the Django-rendered pages |

Render supplies its own hostname automatically. None of these are committed.

## Deployment

1. **Neon:** create a project and copy its direct connection string.
2. **Cloudinary:** create a free account and copy the `CLOUDINARY_URL`.
3. **Render:** create the service from this repo (`render.yaml` is included). The build runs `build.sh`, which installs packages, collects static files, applies migrations, and seeds the service types. Set the variables above in the dashboard.
4. Add your front end's address to `CORS_ALLOWED_ORIGINS`.

## Testing

The API's behavior (signup, uploads, filtering, pagination, validation errors, token handling) is covered by integration tests in the front end repo, which run against this API. Unit tests in this repo are a next step.
