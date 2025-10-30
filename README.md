# Event Management System (Django + DRF + Celery)

## Requirements
- Python 3.10+
- Redis (for Celery broker / backend)
- pip

## Setup
1. Create & activate venv:
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate

2. Install dependencies:
   pip install -r requirements.txt

3. Run migrations:
   python manage.py makemigrations
   python manage.py migrate

4. Create a superuser:
   python manage.py createsuperuser

5. Start Redis:
   - Locally: install redis and run `redis-server`
   - Or via Docker:
     docker run -p 6379:6379 -d redis:7

6. Start Celery worker:
   celery -A ems_project worker --loglevel=info

   (If you want to run celery in the background, consider using supervisor or systemd)

7. Start Django server:
   python manage.py runserver

## API Endpoints (examples)
- Obtain JWT: POST /api/token/ { "username": "...", "password": "..." }
- Refresh JWT: POST /api/token/refresh/
- Events list: GET /api/events/
- Event detail: GET /api/events/{id}/
- Create event: POST /api/events/ (Auth required)
- RSVP: POST /api/events/{id}/rsvp/ (Auth required)
- Create review: POST /api/events/{id}/reviews/ (Auth required)

## Running tests
pytest or
python manage.py test

## Notes
- Emails are printed to console by default (settings.py uses console backend).
- For production, set real EMAIL_BACKEND and secure SECRET_KEY, DEBUG=False, and use PostgreSQL.
