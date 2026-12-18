# Putting SENTINEL AI on the internet

No card? See [DEPLOY-FREE.md](DEPLOY-FREE.md) for a free Hugging Face Space with a free Neon database. The rest of this page is the paid Render route.

One container serves the API and the dashboard. It needs PostgreSQL, a disk for the data, and at least 2 GB of memory.

## What it costs and what you need

- A host account with a payment method. On Render, the blueprint in `render.yaml` asks for a web service with 2 GB and a 5 GB disk, plus a small PostgreSQL. From Render's pricing page in December 2026, on the free Hobby workspace: web service `1c-2g` 25 USD, PostgreSQL `0.1c-256mb` 6 USD, a 5 GB disk 1.25 USD, so about 32 USD a month. Check the pricing page before you apply it.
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

## What has been tested

The container was built and run on a developer PC as a brand-new server: an empty PostgreSQL 16, a `postgres://` style database URL (as hosts provide), the administrator created from environment variables, the data imported from the bundle, then every read endpoint called while signed in. Also checked: the open setup page is switched off and its link hidden, `/docs` is off, the security headers are present, and a restart keeps the data and does not create a second administrator. It uses about 0.9 GB of memory with both datasets loaded.

## Honest limits

- It has not finished deploying on Render itself. `render.yaml` was corrected to Render's current plan ids (`1c-2g`, `0.1c-256mb`); the first attempt used old names such as `standard`, which Render rejected.
- The server runs Python 3.12; development ran on Python 3.14. The container's tests ran against 3.12 only through the endpoint checks above, not the full test suite.
- Uploading new datasets of 500 MB through a hosted service may hit the host's request or time limits.
- All signed-in users can see all datasets.
- The AI analyst was not enabled in the container test (no key was given to it).
