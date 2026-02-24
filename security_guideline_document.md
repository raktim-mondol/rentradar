# RentRadar Security Guidelines

This document outlines security principles and implementation requirements specific to RentRadar, an AI-powered rental intelligence platform for Australia. It integrates core security practices across authentication, data protection, API security, infrastructure, and dependency management to ensure a secure-by-design application.

--

## 1. Security-by-Design Principles

- **Least Privilege**: Grant services, users, and components only the permissions they require. Leverage Supabase Row-Level Security (RLS) and scoped API keys.  
- **Defense in Depth**: Layer protections (e.g., TLS, authentication, authorization, input validation, rate limiting).  
- **Fail Securely**: On errors or timeouts, return generic messages; never expose stack traces or internal paths.  
- **Secure Defaults**: Enable strict CORS policies, HTTP security headers, and default-mostly-deny rules in RLS.  
- **Keep Security Simple**: Use established libraries (FastAPI security utilities, Zod, passlib). Avoid custom cryptography.  

--

## 2. Authentication & Access Control

### 2.1 User Authentication
- Use **Supabase Auth** (JWT, RS256) for sign-up, login, magic links, and optional MFA.  
- Enforce strong password policies: minimum 12 characters, mixed-case letters, digits, symbols.  
- Store passwords hashed with **Argon2** via passlib.  
- Protect tokens in `HttpOnly`, `Secure`, `SameSite=Strict` cookies for web; secure storage in mobile keychain.

### 2.2 Session & Token Management
- Short-lived access tokens (15–30 min). Use rotating refresh tokens with `refresh_token` stored server-side or in secure cookie.  
- Implement token revocation via Redis-based denylist.  
- Prevent session fixation: issue new session identifiers on login and privilege changes.

### 2.3 Role-Based Access Control (RBAC)
- Define roles: **free_renter**, **premium_renter**, **landlord**, **investor**, **agency**, **admin**.  
- Enforce authorization at server-side endpoints (FastAPI dependencies) and database-level via Supabase RLS policies.  
- Embed custom claims (`role`, `suburb_watchlist_ids`) in JWT.  
- Validate scopes in FastAPI using `Security(..., scopes=["role:landlord"])`.

--

## 3. Input Handling & Processing

### 3.1 Sanitize & Validate Inputs
- Use **Zod** schemas in Next.js (App Router) to validate request payloads in Server Actions.  
- In FastAPI, define strict **Pydantic v2** models (`extra="forbid"`, `strict=True`) for all request bodies and query parameters.  
- Reject unexpected fields to mitigate mass-assignment vulnerabilities.

### 3.2 Prevent Injection Attacks
- Use parameterized queries or Supabase client libraries; avoid string concatenation for SQL.  
- For any direct SQL in FastAPI, employ prepared statements via `asyncpg` or SQLAlchemy with bind parameters.  

### 3.3 File Upload Security
- Validate file types via **python-magic**; limit size to safe thresholds (e.g., 2 MB).  
- Store uploads in Supabase Storage with private buckets; serve via signed URLs.  
- Sanitize filenames; strip path components to prevent traversal.

--

## 4. Data Protection & Privacy

### 4.1 Data in Transit & At Rest
- Enforce **HTTPS (TLS 1.2+)** on all endpoints; redirect HTTP → HTTPS.  
- Encrypt database connections (RDS SSL) and Redis channels (TLS).  
- Enable at-rest encryption for RDS and S3 buckets in AWS.

### 4.2 Secrets Management
- Store all secrets (DB credentials, JWT private keys, Stripe keys) in a managed vault (AWS Secrets Manager or environment variables injected via CI/CD).  
- Never commit secrets to Git. Enforce pre-commit scanning (e.g., GitHub Secret Scanning).

### 4.3 Sensitive Data Handling
- Avoid storing PII beyond what’s required; minimize retention to 7 years for auditing.  
- Mask or hash identifiers for reporting.  
- Comply with Australian Privacy Act (data residency in ap-southeast-2) and NDB breach reporting within 72 hours.

--

## 5. API & Service Security

### 5.1 HTTPS and CORS
- Host all services behind TLS termination (AWS ALB or API Gateway).  
- Set restrictive **CORS**: allow only `https://app.rentradar.com` and mobile origin if needed; disallow wildcard `*` in production.

### 5.2 Rate Limiting & Throttling
- Implement Redis-backed rate limiting (fastapi-limiter) on FastAPI endpoints.  
- Apply tiered limits for B2B API keys (e.g., 10 k/mo, 100 k/mo). Expose rate-limit headers (`X-RateLimit-Remaining`, `X-RateLimit-Reset`).

### 5.3 Versioning & Least Exposure
- Prefix all endpoints with `/v1/`; deprecate old versions with scheduled sunset.  
- Return minimal fields in responses; avoid exposing internal IDs or raw database schemas.

### 5.4 Authentication for B2B API
- Issue **publishable** (read-only) and **secret** (revocable) API keys per agency account via admin dashboard.  
- Require `X-API-Key` header; validate against hashed keys in Supabase.  
- Log all API key usage for auditing; support key rotation.

--

## 6. Web & Mobile Security Hygiene

### 6.1 Security Headers
- Configure common headers via Next.js middleware and Nginx:  
  - `Content-Security-Policy`: restrict scripts/styles to self and trusted CDNs.  
  - `Strict-Transport-Security`: `max-age=63072000; includeSubDomains; preload`.  
  - `X-Content-Type-Options`: `nosniff`.  
  - `X-Frame-Options`: `DENY`.  
  - `Referrer-Policy`: `strict-origin-when-cross-origin`.

### 6.2 CSRF Protection
- For state-changing operations in Next.js, use the **Synchronizer Token Pattern** (anti-CSRF token in cookie and request header).  
- For FastAPI form submissions, validate `Origin`/`Referer` headers.

### 6.3 Cookie Hardening
- Set cookies with `Secure`, `HttpOnly`, `SameSite=Strict`.  
- Use separate cookie for refresh token; access token can be bearer in memory.

### 6.4 Client-Side Storage
- Avoid storing JWTs or secrets in `localStorage` or `sessionStorage`. Use memory storage or secure cookies.  

--

## 7. Infrastructure & Configuration Management

### 7.1 Host Hardening
- AWS resources in **ap-southeast-2** only; no cross-region PII replication.  
- Lock down security groups to necessary ports (e.g., 443 for HTTP, 5432 for DB only from backend subnets).  
- Disable public IPs on database/RDS; use private subnets with NAT.

### 7.2 TLS & Cipher Suites
- Use TLS 1.2+ and strong ciphers (ECDHE-RSA-AES256-GCM-SHA384).  
- Disable SSLv3, TLS 1.0/1.1.

### 7.3 Patching & Updates
- Automate OS and dependency updates; integrate SCA scans (GitHub Dependabot, Snyk).  
- Regularly review Docker base images; use minimal images (e.g., Alpine Python).  

### 7.4 Logging & Monitoring
- Centralize logs in **AWS CloudWatch** or Elastic Stack.  
- Mask sensitive data in logs (no passwords, tokens).  
- Set alerts on unusual activity (failed logins, 5xx rates, rate-limit breaches).

### 7.5 CI/CD Security
- Enforce branch protection and require code reviews.  
- Run automated linting, static analysis (Bandit, ESLint), and dynamic scans.  
- Inject secrets into pipelines via secure vault integrations.

--

## 8. Dependency Management

- Maintain lockfiles (`package-lock.json`, `poetry.lock`).  
- Vet packages for maintenance activity and CVE history.  
- Schedule regular dependency audits (quarterly).  
- Limit dependencies to essentials; remove unused packages promptly.

--

## 9. Mobile Application Security

- Use **React Native** secure storage modules (e.g., `react-native-keychain`) for tokens.  
- Enforce **App Transport Security** (iOS) and **Network Security Configuration** (Android) to allow only TLS connections.  
- Implement device-based MFA if possible (Touch/Face ID).

--

## 10. DevOps & CI/CD Security

- Container images scanned for vulnerabilities via tools like Trivy.  
- Define least-privileged IAM roles for CI/CD pipelines.  
- Store credentials in IAM roles or OIDC rather than long-lived keys.  
- Use automated rollback on failed deployments; run canary releases for critical services.

--

Adhering to these guidelines will help ensure RentRadar remains secure, resilient, and compliant as it scales to serve renters, landlords, investors, and agencies across Australia.