# Putting SENTINEL AI on the internet

One container serves the API and the dashboard. It needs PostgreSQL, a disk for the data, and at least 2 GB of memory.

## What it costs and what you need

- A host account with a payment method. On Render, the blueprint in `render.yaml` asks for a web service with 2 GB and a 5 GB disk, plus a small PostgreSQL. Expect roughly 30 to 40 USD a month at current list prices; check the pricing page before you apply it.
- A strong password for the administrator (12 or more characters).
- Optional: an AI key (`SENTINEL_GEMINI_API_KEY` or `SENTINEL_ANTHROPIC_API_KEY`). Every question sends results to that provider and is billed to you.

## Steps (Render)

1. On the machine that has the results, create the bundle (about 250 MB, no users or passwords inside):
   `cd backend; ..\.venv\Scripts\python -m app.bundle export ..\bundle.zip`
2. Sign in at render.com, choose New, then Blueprint, and pick the GitHub repository `Rajamurugan181707/sentinel-ai`.
3. When asked, enter `SENTINEL_ADMIN_EMAIL` and `SENTINEL_ADMIN_PASSWORD` (and the AI key if you want the analyst). The first start creates that administrator. The first-time setup page is switched off on the server.
4. When the service is live, open its shell or SSH session and copy `bundle.zip` to `/data`, then run once:
   `python -m app.bundle import /data/bundle.zip`
   Render's SSH instructions: the service's Connect menu. Then reload the site and sign in.
5. Create further users from an administrator account, with the viewer role for people who should only look.

## After it is live

- Open the site over `https` only. The sign-in token travels in a header, so plain `http` would expose it.
- Delete `bundle.zip` from the server once imported.
- Rate limits and sign-in lockouts are kept in memory, so run one instance, not several.
- Back up the database and `/data`; both hold results that took hours to produce.

## Honest limits

- The container has not been built or run here (Docker was not available on this machine). The Dockerfile and `render.yaml` are written to Render's documented format but untested. Expect to fix small things on the first deploy, and check the build log.
- The server runs Python 3.12; development and all tests ran on Python 3.14.
- Uploading new datasets of 500 MB through a hosted service may hit the host's request or time limits.
- All signed-in users can see all datasets.
