# Backend Structure Document

This document explains the backend architecture, databases, APIs, hosting, infrastructure, security, and monitoring for RentRadar. It’s written in everyday language so anyone can understand how the system works.

## 1. Backend Architecture

Overall, the backend is a set of microservices and serverless functions that talk to each other over HTTP and message queues. We use proven design patterns and frameworks to keep the code organized, scalable, and fast.

• **FastAPI Services**: Python + FastAPI powers our core HTTP APIs—including ML forecast endpoints and the white-label B2B API. FastAPI auto‐generates interactive docs (Swagger) and validates data.  
• **Containerization**: Each service (FastAPI, ETL jobs, workers) runs in a Docker container. This ensures everyone runs the same code with the same settings, whether on a developer’s laptop or in production.  
• **Serverless & Event-Driven**: We use AWS Lambda or SageMaker endpoints for on-demand ML inference and AWS EventBridge + Lambda for scheduled data ingestion.  

How we meet key goals:  
• **Scalability**: Services run behind auto-scaling groups in AWS ECS/Fargate, so they grow or shrink based on traffic. Lambda functions scale automatically with events.  
• **Maintainability**: Code lives in Git, we use pull requests with code reviews, CI/CD pipelines run tests and deployments automatically.  
• **Performance**: We cache frequent queries in Redis and use HTTP caching in Next.js for frontend data. ML forecasts for unseen suburbs run under 2 seconds; cached responses return under 200 ms.

## 2. Database Management

We rely on two main data stores plus a caching layer:  

• **Primary Database**: Supabase (PostgreSQL) stores structured data—users, subscriptions, forecasts, alerts, property appraisals, investor watchlists, API keys, and usage logs.  
  – We use Row-Level Security (RLS) to ensure each user or service sees only the data they’re allowed to.  
  – Secrets and database credentials are stored in AWS Secrets Manager and environment variables.  
• **Secondary Cache**: Redis (via AWS ElastiCache) caches suburb forecasts, vacancy rates, affordability scores, and rate-limit counters. This prevents repeated heavy queries and keeps response times low.  
• **File Storage**: Supabase File Storage (backed by S3) holds exported PDF and CSV reports.  

Data flows:  
1. Every 15 minutes, EventBridge triggers a Lambda/ETL job to pull new data from Domain, PropTrack, CoreLogic, and ABS.  
2. Raw data lands in staging tables in PostgreSQL, then a worker cleans and transforms it into analytics tables.  
3. ML jobs train or update models periodically; inference happens via FastAPI or SageMaker.  
4. Frontends and B2B clients request data; if it’s cached in Redis, we return it immediately; otherwise we query Postgres or run an inference.

## 3. Database Schema

Below is a human-readable summary of our main tables, followed by PostgreSQL CREATE statements for key tables.

### 3.1 Human-Readable Schema

• **users**: One row per user, with email, name, hashed password, role (renter, landlord, investor, agency, admin), subscription plan, Stripe customer ID, and timestamps.  
• **suburbs**: Master list of Australian suburbs (name, state, ABS code, boundary polygon ref).  
• **forecasts**: Rent forecasts per suburb by forecast_date, predicted_rent_low, predicted_rent_high, confidence_score.  
• **vacancy_rates**: Vacancy % per suburb and date.  
• **affordability_scores**: Percent of local income spent on rent per suburb and date.  
• **alerts**: User-defined triggers—suburb, condition type (rent, vacancy), threshold, channels.  
• **alert_events**: Records of alert triggers with timestamp and channel delivered.  
• **properties**: Landlord appraisal inputs—user_id, suburb_id, bedrooms, bathrooms, property_type.  
• **appraisals**: Calculated low/median/high rent estimates, comparables.  
• **investor_watchlists**: Suburbs that an investor is tracking.  
• **yields**: Yield %, days_on_market, capital_growth per suburb for investors.  
• **api_keys**: B2B clients’ API keys, plan tier, rate limits, usage counts.  
• **billing_events**: Webhook log of Stripe events: payment_succeeded, payment_failed, plan_changes.  

### 3.2 PostgreSQL Schema (Key Tables)

```sql
-- users table
CREATE TABLE users (
  id UUID PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  name TEXT,
  password_hash TEXT,
  role TEXT NOT NULL,
  stripe_customer_id TEXT,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- suburbs table
CREATE TABLE suburbs (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  state TEXT NOT NULL,
  abs_code TEXT UNIQUE NOT NULL,
  boundary_geojson JSONB
);

-- forecasts table
CREATE TABLE forecasts (
  id SERIAL PRIMARY KEY,
  suburb_id INT REFERENCES suburbs(id),
  forecast_date DATE NOT NULL,
  rent_low NUMERIC,
  rent_high NUMERIC,
  confidence_score NUMERIC,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- alerts table
CREATE TABLE alerts (
  id SERIAL PRIMARY KEY,
  user_id UUID REFERENCES users(id),
  suburb_id INT REFERENCES suburbs(id),
  type TEXT,           -- 'rent' or 'vacancy'
  threshold NUMERIC,
  channels TEXT[],     -- ['email','in-app','push','sms']
  is_active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- api_keys table (B2B)
CREATE TABLE api_keys (
  id UUID PRIMARY KEY,
  client_id UUID REFERENCES users(id),
  key TEXT UNIQUE NOT NULL,
  plan TEXT,           -- 'standard' or 'premium'
  rate_limit INT,
  usage_count INT DEFAULT 0,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now()
);
```

Additional tables follow similar patterns for vacancy_rates, affordability_scores, appraisals, yields, billing_events, etc.

## 4. API Design and Endpoints

We use RESTful APIs with JSON. Frontend apps and B2B clients authenticate differently.

### 4.1 Frontend / Mobile Endpoints

Base URL: https://api.rentradar.com

• **POST /auth/signup** – Register a new user  
• **POST /auth/login** – Log in and return JWT token  
• **GET /user/profile** – Get current user profile (JWT in Authorization header)  
• **PUT /user/profile** – Update name/email/password  
• **GET /suburbs** – Search suburbs by name  
• **GET /suburbs/{id}/forecast** – Latest rent forecast  
• **GET /suburbs/{id}/vacancy** – Latest vacancy rate  
• **GET /suburbs/{id}/affordability** – Latest affordability score  
• **POST /alerts** – Create an alert  
• **GET /alerts** – List user alerts  
• **PUT /alerts/{id}** – Update alert  
• **DELETE /alerts/{id}** – Remove alert  
• **POST /properties/appraisal** – Request a rent appraisal  
• **GET /investor/watchlist** – List watched suburbs  
• **POST /investor/watchlist** – Add suburb to watchlist  
• **DELETE /investor/watchlist/{suburb_id}** – Remove from watchlist  
• **GET /investor/{suburb_id}/yield** – Get yield metrics  

Authentication: Bearer JWT token issued by Supabase Auth.  

### 4.2 White-Label B2B API

Base URL: https://api.rentradar.com/api/v1

• **X-API-Key** header for authentication  
• **GET /suburb/{suburb_name}/forecast** – 3–6 month forecast  
• **GET /suburb/{suburb_name}/vacancy-rate** – Vacancy history  
• **GET /suburb/{suburb_name}/affordability** – Affordability score  
• **POST /property/appraisal** – Input specs, return low/median/high estimates  
• **GET /suburbs/heatmap** – Bulk vacancy data for all suburbs  
• **GET /investor/yield/{suburb_name}** – Yield %, DOM, growth  

Responses: JSON with standard fields: suburb_id, timestamp, data payload, confidence.  
Rate limits: Tiered by plan (10k or 100k calls/month). Headers: `X-RateLimit-Remaining`, `X-RateLimit-Reset`.

## 5. Hosting Solutions

We host everything in AWS’s Sydney region (ap-southeast-2) to comply with data residency rules and give Australian users low latency.  

• **AWS ECS/Fargate**: Dockerized FastAPI services. Auto-scaling based on CPU/memory.  
• **AWS RDS (PostgreSQL)**: Multi-AZ for high availability, daily snapshots with 30-day retention.  
• **AWS ElastiCache (Redis)**: Cluster mode enabled for caching and rate limiting.  
• **AWS Lambda / SageMaker**: ML inference endpoints and ETL schedulers.  
• **S3 + CloudFront**: Static assets, PDF/CSV exports, and CDN for global caching.  
• **Vercel**: Hosts the Next.js frontend on its edge network with zero-config deployments.  

This setup delivers 99.9% uptime, automatic scaling under load, and controlled costs via on-demand resources.

## 6. Infrastructure Components

### 6.1 Traffic Management

• **ALB (Application Load Balancer)** in front of ECS services to distribute HTTP(s) traffic.  
• **Route 53** handles DNS and health-check-based failover.  

### 6.2 Caching & CDN

• **Redis** caches API responses and manages pub/sub for alert triggers.  
• **CloudFront** caches static files and edge blocks against DDoS.  

### 6.3 Event & Messaging

• **EventBridge** triggers scheduled data fetches every 15 minutes.  
• **SQS** or **SNS** can queue heavy tasks (e.g., PDF generation) and retry on failure.  

### 6.4 CI/CD Pipeline

• **GitHub Actions** (or CircleCI) runs tests, linting, and builds Docker images.  
• **ECR** stores container images.  
• **CodeDeploy** or GitHub–ECS integration deploys new containers automatically.  

## 7. Security Measures

We build security into every layer to keep data safe and comply with regulations.

• **HTTPS (TLS everywhere)**: All API and web traffic is encrypted.  
• **JWT & RLS**: Supabase issues RS256-signed tokens; PostgreSQL RLS enforces row-level access.  
• **Secrets Management**: API keys, DB credentials, and Stripe keys in AWS Secrets Manager or environment variables—never in code.  
• **Authentication**: Supabase Auth for email/password, OAuth, and optional MFA.  
• **API Keys**: B2B clients use secret keys for API access; rotated and stored securely.  
• **Rate Limiting**: Redis-backed throttling on both user-facing and B2B endpoints.  
• **WAF**: AWS Web Application Firewall to block common exploits.  
• **Compliance**:  
  – Australian Privacy Act: Data stored only in Sydney; user consent on signup; breach notification plan.  
  – ACL & GST: Clear subscription terms, 10% GST via Stripe Tax, tax invoices.  
  – API ToS: We respect Domain, PropTrack, CoreLogic licensing; we don’t scrape unauthorized sources.  

## 8. Monitoring and Maintenance

We track performance, error rates, and infrastructure health continuously.

• **AWS CloudWatch**: Metrics (CPU, memory, latency), logs, and alarms on SLA breaches.  
• **Sentry**: Captures application errors and stack traces in FastAPI and frontend.  
• **Datadog / Prometheus + Grafana**: Optional end-to-end tracing and dashboards for deeper insights.  
• **Health Checks**: ALB probes ECS tasks; Route 53 monitors endpoints.  
• **Backup & Recovery**: RDS snapshots daily; point-in-time recovery enabled; disaster drills quarterly.  
• **Maintenance Windows**: Scheduled for off-peak hours; automated migrations via Liquibase or Flyway.  

## 9. Conclusion and Overall Backend Summary

RentRadar’s backend is a modern, scalable, and secure platform that:  
• Serves real-time AI-driven rent forecasts and market insights.  
• Supports multiple user roles—from free renters to B2B agencies—each with tailored endpoints and data access.  
• Uses AWS in Sydney for reliable hosting, data residency, and low latency.  
• Implements robust security, compliance with Australian laws, and clear audit trails.  
• Relies on containerization, serverless, and auto-scaling to meet demand while controlling costs.  

Unique aspects include:  
• FastAPI + Supabase combo for rapid development and secure row-level controls.  
• Redis-powered caching and alert triggers for real-time notifications.  
• White-label API with tiered rate limits and webhook support for agencies.  
• ML pipelines orchestrated via EventBridge + Lambda with optional SageMaker inference.  

This backend foundation aligns with RentRadar’s goals of accuracy, reliability, and ease of use—empowering renters, landlords, investors, and agencies across Australia’s dynamic rental market.