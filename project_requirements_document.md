# RentRadar: AI-Powered Rental Intelligence Platform

## 1. Project Overview
RentRadar is a web and mobile platform that predicts future rent prices and market trends for any Australian suburb before listings appear. By combining real-time data from official property APIs (Domain, PropTrack, CoreLogic) and government sources (ABS, GNAF boundaries), RentRadar helps renters discover affordable neighbourhoods, empowers landlords with instant rent appraisals, and offers investors yield tracking and hotspot alerts. A key goal is to deliver accurate 3–6-month rent forecasts, vacancy heatmaps, affordability scores, and custom alerts—all in one intuitive dashboard.

This platform is being built to solve the problem of reactive renting and property management: today, most users react to live listings rather than anticipate market shifts. The success of RentRadar will be measured by forecast accuracy (target within ±5%), user engagement (monthly active users and alert-triggered actions), and customer conversion on subscription tiers. Long-term objectives include launching a white-label API for real-estate agencies, scaling to support 100K+ suburb queries per month, and maintaining 99.9% uptime in the Australia (ap-southeast-2) region.

## 2. In-Scope vs. Out-of-Scope

In-Scope (MVP Phase 1)
• Suburb Rent Predictor: AI-powered 3–6-month forecast with confidence intervals
• Rental Affordability Score: Income-to-rent ratio per suburb
• Vacancy Rate Heatmap: Interactive Mapbox overlay of vacancy tightness
• Price Alert System: In-app, email, mobile push and optional SMS alerts
• Landlord Appraisal Tool: Low/median/high rent estimates based on inputs
• Investor Yield Tracker: Rental yield, days-on-market, capital growth charts
• Authentication & Subscriptions: Email signup, Supabase auth, Stripe billing
• Dashboard & Suburb Detail Pages: Search, save suburbs, view key metrics
• Exportable Reports: PDF & CSV for forecasts, affordability, vacancy data
• Scheduled Emails: Weekly/monthly digests per user role
• White-Label B2B API (v1): JSON endpoints for forecasts, vacancy, appraisal
• Data Pipeline & Caching: FastAPI + Redis + Supabase + scheduled ETL jobs
• Mapping Integration: Mapbox GL JS with Australian suburb boundaries

Out-of-Scope (Phase 2+)
• Computer Vision on property photos or NLP on news feeds
• On-site listing detection via web scraping (only official APIs used)
• Chatbot interface for natural-language market queries
• Multi-region hosting or global data residency
• Third-party marketplace integrations (e.g., realestate.com.au embeds)
• Offline/desktop application
• Advanced climate or mobility data streams

## 3. User Flow
A new user lands on the RentRadar homepage, reads a concise value proposition, and clicks “Get started.” They register with email/password or OAuth, confirm their email, and choose a user type (Free Renter, Premium Renter, Landlord, Investor, or Agency). After entering billing details via Stripe Checkout, they arrive at the main Dashboard. Here they see saved suburbs (empty at first), quick links to tools, and a map view. They type a suburb name into the search bar, select an autocomplete suggestion, and land on the Suburb Detail page.

On the Suburb Detail page, users review a forecast chart, affordability score gauge, and an interactive vacancy heatmap. They click “Set Alert,” specify a budget or vacancy threshold, and choose notification channels (in-app/email/push). If they’re a landlord, they switch to the Appraisal tab, fill in property specs, and get low/median/high rent estimates instantly. Investors navigate to the Yield Tracker, add suburbs to their watchlist, and review yield percentages and hotspot rankings. From Settings, they manage profiles, subscription plans, notification preferences, and export schedules.

## 4. Core Features
• **Authentication & Subscriptions**: Email + OAuth signup, Supabase auth, Stripe Billing (recurring, pay-per-report, free trials).
• **Suburb Rent Predictor**: FastAPI endpoints running XGBoost models, served with 3–6-month forecasts and confidence intervals.
• **Rental Affordability Score**: Calculation of local median income vs. forecast rent.
• **Vacancy Rate Heatmap**: Mapbox GL JS choropleth layer of vacancy data with suburb polygons.
• **Price Alert System**: Real-time alerts via in-app (Supabase Realtime), email (SendGrid/AWS SES), push (FCM), optional SMS (Twilio).
• **Landlord Appraisal Tool**: Input form (beds, baths, type, suburb) → low/median/high estimates, comparables.
• **Investor Yield Tracker**: Yield %, days-on-market, capital growth charts and weekly digests.
• **White-Label B2B API**: JSON v1 endpoints (forecast, vacancy, affordability, appraisal, heatmap, yield), API key auth, rate limit headers.
• **Exportable Reports & Scheduled Emails**: PDF (branded), CSV for data export; weekly/monthly email digests.
• **Dashboard & Suburb Pages**: React/Next.js UI with shadcn components, Tailwind styling.
• **Mapping**: Mapbox integration with custom styling and Australian boundary GeoJSON overlays.
• **Data Pipeline**: Poll external APIs every 15 mins, transform/store in PostgreSQL, serve via FastAPI, cache in Redis.

## 5. Tech Stack & Tools
• Frontend Web: Next.js 16 (App Router), TypeScript, Tailwind CSS, shadcn/UI components
• Mobile App: React Native (TypeScript) for iOS & Android, shared UI library
• Backend: Python + FastAPI for ML endpoints and B2B API
• Database & Auth: Supabase (PostgreSQL, RLS, file storage, real-time)
• Caching & Pub/Sub: Redis (AWS ElastiCache)
• Mapping: Mapbox GL JS + Australian GNAF/ABS boundary GeoJSON
• ML Models: XGBoost / Scikit-learn trained on Domain free tier + ABS; future PropTrack & CoreLogic
• AI Services: GPT-4o for suburb report generation; Claude 3.5 for anomaly detection & email drafts
• DevOps: Docker containers, CI/CD pipelines, Vercel hosting (frontend), AWS ECS/Fargate (backend), AWS RDS, Lambda/SageMaker
• Notifications: SendGrid/AWS SES (email), Firebase Cloud Messaging (mobile), Twilio (SMS)
• Payments: Stripe Billing, Checkout, Tax, Invoicing, Customer Portal

## 6. Non-Functional Requirements
• **Performance**: 99.9% uptime; cached suburbs served <200 ms; uncached ML forecasts <2 s.
• **Scalability**: Horizontal autoscaling for FastAPI services; Supabase Realtime optimized per best practices; Redis cluster for high concurrency.
• **Security & Compliance**: HTTPS everywhere; environment-based secret management; Australia data residency (ap-southeast-2); GDPR-style privacy; NDB breach response; RLS policies on Realtime.
• **Usability & Accessibility**: Responsive UI with dark/light modes; WCAG AA compliance for core pages; intuitive chart tooltips and map controls.

## 7. Constraints & Assumptions
• Domain free tier + ABS data used initially; PropTrack/CoreLogic onboarded when revenue permits.
• GPT-4o & Claude 3.5 availability and API quotas.
• Mapbox attribution required; US-style pricing applies to high-traffic maps.
• Supabase key model upgrade (Publishable / Secret Keys) to be implemented.
• Stripe supports Australian GST via Stripe Tax and local payment methods.
• B2B API sub-licensing permitted by external API ToS; formal contracts in place.

## 8. Known Issues & Potential Pitfalls
• **API Rate Limits**: Domain/PropTrack/CoreLogic quotas—implement back-off and caching.
• **Model Drift**: Rental market can change rapidly; retraining pipeline and monitoring required.
• **Cache Invalidation**: Use Redis tags or TTLs carefully to avoid stale data.
• **Realtime Concurrency**: Supabase Postgres Changes scale quadratically; use broadcast for high-fanout channels.
• **Email Deliverability**: Monitor SES/SendGrid bounces and use verified domains.
• **Webhook Reliability**: Implement retry logic (dead-letter queue) for agency webhooks.
• **Compliance Changes**: Watch for API ToS updates and Australian privacy law amendments.

*This PRD provides a clear, unambiguous blueprint for building RentRadar’s core functionality, ensuring subsequent technical documents can be derived without guesswork.*