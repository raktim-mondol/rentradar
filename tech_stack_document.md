# Tech Stack Document for RentRadar

This document explains, in everyday language, why we chose each technology for building RentRadar, our AI-powered rental intelligence platform for Australia.

## 1. Frontend Technologies

We use two sets of tools to build web and mobile interfaces that are fast, responsive, and easy to maintain.

**Web App**
- Next.js 16 (App Router):
  • Handles page routing and server-side rendering, which means pages load quickly and are good for SEO (search engines).
  • The App Router makes it easy to split code and cache parts of the page.
- TypeScript:
  • Adds clear types to JavaScript, helping catch errors early and making code easier to understand and refactor.
- Tailwind CSS:
  • A utility-first styling framework that lets us build consistent designs quickly without writing custom CSS from scratch.
- shadcn/UI components:
  • A library of pre-built, accessible UI elements (buttons, forms, modals) styled with Tailwind, so we stay consistent and accessible.

**Mobile App**
- React Native (TypeScript):
  • Lets us write one codebase in TypeScript that runs on both iOS and Android, ensuring feature parity and faster updates.
  • We share design patterns and some components between web and mobile for consistency.

How this enhances the user experience:
- Fast load times and smooth navigation thanks to Next.js and React Native.
- Consistent, polished look across devices via Tailwind CSS and shadcn/UI.
- Fewer bugs and clearer code with TypeScript.

## 2. Backend Technologies

Our backend powers the core features—data storage, machine-learning forecasts, user authentication, and real-time updates.

**Core Framework**
- Python + FastAPI:
  • FastAPI is lightweight and lets us define HTTP endpoints (APIs) quickly, with built-in support for data validation and auto-generated API docs (Swagger).
  • Ideal for serving our ML forecasts and white-label API.

**Database & Authentication**
- Supabase (PostgreSQL, Authentication, File Storage, Realtime):
  • PostgreSQL stores all structured data (user profiles, saved suburbs, forecasts, alerts).
  • Supabase’s built-in authentication handles sign-up, login, password resets, and Role-Level Security (RLS) at the database level.
  • File storage holds any uploaded files (e.g., exported PDFs).
  • Realtime features power in-app notifications when conditions are met.

**Caching & Pub/Sub**
- Redis (AWS ElastiCache):
  • Speeds up repeated data fetches (e.g., frequently requested suburb forecasts).
  • Manages alert triggers and rate limiting for the white-label API.

**Machine Learning Models**
- XGBoost and Scikit-learn:
  • Proven libraries for regression models, used to forecast 3–6-month rent trends.
  • Trained on official data from Domain (free tier), ABS, and later PropTrack/CoreLogic.

**AI Services**
- GPT-4o (OpenAI): Generates human-readable suburb reports and market summaries.
- Claude 3.5 (Anthropic): Detects anomalies and drafts email alert copy.

How these work together:
1. Data from property APIs and government sources is polled regularly (every 15 minutes).
2. Raw data is stored in PostgreSQL.
3. Feature engineering enriches data with ABS demographics.
4. FastAPI endpoints load ML models, compute forecasts, and return results (cached in Redis).
5. Frontends consume these APIs to display forecasts, maps, charts, and alerts.

## 3. Infrastructure and Deployment

We chose cloud platforms and deployment practices that ensure reliability, scalability, and easy maintenance.

**Containerization**
- Docker:
  • Packages each service (FastAPI, data-pipeline tasks) with its dependencies, ensuring consistent behavior everywhere.

**Hosting & Cloud Services**
- Vercel (Web Frontend):
  • Provides zero-config deployments for Next.js, global CDN edge caching for fast page loads.
- AWS (Backend & Data Services) in ap-southeast-2 (Sydney):
  • ECS/Fargate runs our Dockerized FastAPI services with automatic scaling.
  • RDS (PostgreSQL) with Multi-AZ for high availability.
  • ElastiCache for Redis clusters.
  • Lambda or SageMaker hosts ML inference jobs when needed.
  • S3 + CloudFront for hosting static assets and file exports.
  • EventBridge + Lambda for scheduled ETL jobs (polling external APIs).

**CI/CD & Version Control**
- Git and GitHub (or similar):
  • All code in version control, with pull requests for reviews.
- CI/CD Pipelines (GitHub Actions, CircleCI, etc.):
  • Automated testing, linting, security scans, and deployments on every push to main or release branches.

Why this matters:
- Containers and CI/CD reduce “works on my machine” problems.
- Cloud services in Sydney keep data local (compliance) and offer low latency for Australian users.
- Auto-scaling ensures the platform handles spikes in traffic without manual intervention.

## 4. Third-Party Integrations

RentRadar relies on specialized services to add key functionality quickly and reliably.

**Property & Demographic Data**
- Domain, PropTrack, CoreLogic APIs:
  • Paid and free property listing data for training and real-time stats.
- Australian Bureau of Statistics (ABS) & GNAF Boundaries:
  • Government data on incomes, population, and precise suburb polygons.

**Mapping**
- Mapbox GL JS:
  • Displays interactive heatmaps and suburb boundaries with custom styling (navy/teal brand palette).
  • Supports large-scale choropleth layers and clustering.

**Notifications**
- Email: SendGrid or AWS SES
- Mobile Push: Firebase Cloud Messaging (FCM)
- SMS (optional): Twilio
- Webhooks: Domain’s real-time listing webhooks feed into our alert pipeline.

**Payments & Billing**
- Stripe Billing & Checkout:
  • Manages recurring subscriptions (renter/investor/agency plans).
  • Handles one-off pay-per-report purchases.
  • Stripe Tax applies 10% GST automatically.
  • Customer Portal lets users update cards, view invoices, and cancel plans.

**API Documentation**
- Swagger/OpenAPI (auto-generated by FastAPI) for white-label B2B endpoints.

Benefits of these choices:
- We tap into best-in-class data and services without reinventing the wheel.
- Integrations handle scale, reliability, and compliance for email, payments, and messaging.

## 5. Security and Performance Considerations

We built in safety nets and optimizations from day one to protect user data and ensure a smooth experience.

**Security Measures**
- HTTPS Everywhere:
  • All communication over TLS.
- Environment Variables & Secret Management:
  • API keys and database credentials never hard-coded in source.
- Supabase RLS & JWT (RS256):
  • Database row-level security enforces each user’s allowed data.
  • JSON Web Tokens signed by Supabase Auth protect endpoints.
- Authentication & MFA:
  • Secure signup/login flows via Supabase, with optional multi-factor authentication.
- Data Residency & Privacy:
  • All user and property data stays in AWS Sydney (ap-southeast-2) to comply with Australian Privacy Act.
- Compliance:
  • Notifiable Data Breach plan under the Privacy Act.
  • Clear subscription terms under Australian Consumer Law.
  • Respect API Terms of Service for PropTrack, Domain, CoreLogic.

**Performance Optimizations**
- Redis Caching:
  • Frequently accessed suburb forecasts and lookup tables cached to serve under 200 ms.
- Explicit Caching in Next.js:
  • `use cache` directives and partial pre-rendering for fast page loads.
- Container Auto-Scaling:
  • Backend pods scale out under high load; scale in when idle.
- Rate Limiting & Throttling:
  • Redis-backed limits on white-label API calls and user alerts.
- Monitoring & Alerting:
  • AWS CloudWatch tracks uptime, latency, error rates.
  • Alerts notify engineers on breaches of SLAs or unusual patterns.

## 6. Conclusion and Overall Tech Stack Summary

RentRadar’s tech stack combines modern, proven tools to deliver:
- **Real-time AI forecasts** (FastAPI, XGBoost) with interactive visualizations (Next.js, Mapbox).
- **Unified data and auth layer** (Supabase) for secure, real-time updates.
- **Scalable hosting** (Docker, AWS, Vercel) with automated CI/CD.
- **Rich third-party integrations** for property data, mapping, notifications, and billing.
- **Security and compliance** baked in—from database policies to data residency.

Unique aspects:
- AI-driven suburb reports powered by GPT-4o and Claude 3.5.
- White-label B2B API with tiered rate limits and webhook support.
- Freemium to enterprise subscription model managed seamlessly by Stripe.

Together, these technologies ensure RentRadar remains reliable, secure, and agile as we grow—helping renters, landlords, investors, and agencies make smarter decisions in Australia’s dynamic rental market.