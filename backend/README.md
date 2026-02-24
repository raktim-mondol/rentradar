# RentRadar Backend API

FastAPI backend for the RentRadar Australian rental market intelligence platform.

## Features

- **FastAPI** - Modern async web framework
- **PostgreSQL** - Database with SQLAlchemy 2.0 async ORM
- **Redis** - Caching and session storage
- **JWT Authentication** - Secure token-based auth
- **Stripe Integration** - Payment processing and webhooks
- **Email Notifications** - SendGrid integration
- **Rate Limiting** - Built-in request throttling
- **API Documentation** - Auto-generated OpenAPI/Swagger docs

## Project Structure

```
backend/
├── alembic/              # Database migrations
│   ├── versions/         # Migration files
│   └── env.py            # Alembic configuration
├── app/
│   ├── api/              # API routes
│   │   ├── schemas/      # Pydantic models
│   │   └── v1/           # API v1 endpoints
│   ├── core/             # Core utilities
│   │   ├── config.py     # Settings
│   │   ├── database.py   # DB connection
│   │   ├── deps.py       # FastAPI dependencies
│   │   ├── redis.py      # Redis client
│   │   └── security.py   # Auth utilities
│   ├── models/           # SQLAlchemy models
│   ├── services/         # Business logic
│   ├── utils/            # Helper functions
│   └── main.py           # FastAPI app
├── tests/                # Test files
├── alembic.ini           # Alembic config
├── pyproject.toml        # Project config
├── requirements.txt      # Dependencies
└── run.py                # Development server
```

## Setup

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- Redis 7+

### Installation

1. **Install dependencies:**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your values
   ```

3. **Run database migrations:**
   ```bash
   alembic upgrade head
   ```

4. **Start Redis:**
   ```bash
   redis-server
   ```

5. **Run the development server:**
   ```bash
   python run.py
   ```

The API will be available at `http://localhost:8000`

## API Documentation

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **OpenAPI JSON:** http://localhost:8000/api/v1/openapi.json

## Available Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get tokens
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/logout` - Logout (revoke token)

### Users
- `GET /api/v1/users/me` - Get current user profile
- `PATCH /api/v1/users/me` - Update profile
- `GET /api/v1/users/me/preferences` - Get preferences
- `PATCH /api/v1/users/me/preferences` - Update preferences

### Properties
- `GET /api/v1/properties` - List user's properties
- `POST /api/v1/properties` - Create property
- `GET /api/v1/properties/search` - Search properties
- `GET /api/v1/properties/{id}` - Get property details
- `PATCH /api/v1/properties/{id}` - Update property
- `DELETE /api/v1/properties/{id}` - Delete property
- `POST /api/v1/properties/{id}/track` - Enable tracking
- `DELETE /api/v1/properties/{id}/track` - Disable tracking

### Alerts
- `GET /api/v1/alerts` - List user's alerts
- `POST /api/v1/alerts` - Create alert
- `GET /api/v1/alerts/{id}` - Get alert details
- `PATCH /api/v1/alerts/{id}` - Update alert
- `DELETE /api/v1/alerts/{id}` - Delete alert
- `POST /api/v1/alerts/{id}/pause` - Pause alert
- `POST /api/v1/alerts/{id}/resume` - Resume alert

### Subscriptions
- `GET /api/v1/subscriptions` - List available plans
- `GET /api/v1/subscriptions/current` - Get current subscription
- `GET /api/v1/subscriptions/limits` - Get usage limits
- `POST /api/v1/subscriptions/checkout` - Create Stripe checkout
- `POST /api/v1/subscriptions/portal` - Open billing portal
- `POST /api/v1/subscriptions/cancel` - Cancel subscription

### Webhooks
- `POST /api/v1/webhooks/stripe` - Stripe webhook handler

## Database Models

### Core Models
- **User** - User accounts with roles (user, admin, agency)
- **UserPreference** - User notification and display preferences
- **Property** - Property listings with full details
- **PropertyImage** - Property images
- **Alert** - Property search alerts with filters
- **Subscription** - User subscription records
- **SubscriptionPlan** - Available subscription tiers
- **BillingEvent** - Stripe billing event log
- **APIKey** - API key management

### Market Data Models
- **Suburb** - Australian suburb locations
- **SuburbStats** - Suburb statistics and metrics
- **RentalYieldData** - Rental yield information
- **VacancyRate** - Vacancy rate data
- **HistoricalRentData** - Historical rent prices
- **RentForecast** - AI-powered rent forecasts
- **AutomatedAppraisal** - Property valuations

## Authentication

The API uses JWT tokens for authentication:

1. **Register/Login** to get access and refresh tokens
2. **Include** `Authorization: Bearer <access_token>` header in requests
3. **Refresh** tokens before they expire (30 minutes default)
4. **Logout** to revoke the refresh token

## Rate Limiting

Default limits:
- 100 requests per 60 seconds per user/IP

## Subscription Tiers

| Tier     | Alerts | Properties | API Requests/Day |
|----------|--------|------------|------------------|
| Free     | 5      | 10         | 100              |
| Premium  | 50     | 100        | 1000             |
| Agency   | 500    | 1000       | 10000            |

## Development

### Run Tests
```bash
pytest tests/ -v
```

### Create Migration
```bash
alembic revision --autogenerate -m "description"
```

### Apply Migration
```bash
alembic upgrade head
```

### Rollback Migration
```bash
alembic downgrade -1
```

## Deployment

### Production Build
```bash
python run.py --prod
```

Or using gunicorn:
```bash
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker
```

### Environment Variables
See `.env.example` for all required environment variables.

## License

MIT
