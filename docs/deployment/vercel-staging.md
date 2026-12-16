# OpenRift V1.0 — Vercel Staging Deployment Guide

This guide covers deploying the Next.js 16 website (`website/`) to Vercel for staging and private beta preview.

## Project Settings

- **Root Directory:** `website`
- **Framework Preset:** Next.js
- **Build Command:** `npm run build`
- **Install Command:** `npm ci`
- **Node.js Runtime:** 20.x

## Security & Build Notes

- `website/next.config.ts` enforces strict security headers (`CSP`, `HSTS`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`) and disables `X-Powered-By`.
- No backend secrets or provider tokens are required or embedded in the static frontend bundle.
- Keep `OPENRIFT_PUBLIC_API_URL` (if added later) strictly public; never expose `OPENRIFT_*` backend credentials via `NEXT_PUBLIC_*`.

## Verification

1. Confirm `npm audit --audit-level=high` returns 0 vulnerabilities.
2. Confirm `npm run build` outputs all 15 static routes with 0 TypeScript errors.
3. Verify preview URL loads `/`, `/platform`, `/workflows`, `/solutions`, `/integrations`, `/developers`, `/downloads`, `/security`, `/license`, and `/docs/*`.
