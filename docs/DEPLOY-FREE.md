# Free hosting: Hugging Face Space and a Neon database

Everything here has a free tier and needs no card. The container was built and run as a brand-new server against an empty PostgreSQL, then destroyed and started again with a wiped disk; the data came back and nothing was duplicated.

**How it fits:** a free Space has 16 GB of memory but its disk is erased on every restart or sleep. So the results travel inside the image as `bundle.zip` and are put back at every start (`python -m app.bundle ensure`). Users, sign-in history and result records live in a free Neon PostgreSQL database that keeps them.

## 1. Make the database (Neon)

1. Sign up at neon.com and create a project. Copy its connection string (it starts with `postgresql://` and ends with `?sslmode=require`). Keep it private; it is a password.

## 2. Make the Space (Hugging Face)

1. Sign up at huggingface.co. Create a New Space: SDK **Docker**, template **Blank**, hardware **CPU basic (free)**.
2. Create an access token with **write** permission (Settings, Access Tokens).

## 3. Build the folder and push it

If `bundle.zip` is not in the repository folder yet:
```powershell
cd backend; ..\.venv\Scripts\python -m app.bundle export ..\bundle.zip; cd ..
```
Assemble the Space folder (it lands next to the repository, as `sentinel-space`):
```powershell
powershell -ExecutionPolicy Bypass -File deploy\huggingface\make-space.ps1
```
Push it. When git asks for a password, paste the access token:
```powershell
cd ..\sentinel-space
git remote add space https://huggingface.co/spaces/YOUR_NAME/YOUR_SPACE
git push space main
```
The first push uploads about 220 MB through Git LFS and takes a few minutes.

## 4. Set the secrets (Space, Settings, Variables and secrets)

| Name | Value |
|---|---|
| `SENTINEL_DATABASE_URL` | the Neon connection string |
| `SENTINEL_SECRET_KEY` | a long random string: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `SENTINEL_ADMIN_EMAIL` | your email; the first start creates this administrator |
| `SENTINEL_ADMIN_PASSWORD` | a strong password, 12 characters or more |
| `SENTINEL_BREVO_API_KEY` | optional, for emailed sign-in codes (below) |
| `SENTINEL_SMTP_FROM` | optional, the sender address verified in Brevo |
| `SENTINEL_GEMINI_API_KEY` | optional, turns on the AI analyst (every question is billed to that key) |

Add them as **secrets**, not variables. The Space rebuilds and starts; the site is at `https://YOUR_NAME-YOUR_SPACE.hf.space`.

## 5. Emailed sign-in codes for anyone

Free Spaces usually block the usual mail ports, so the app can send through Brevo's web API instead. Sign up at brevo.com (free: 300 emails a day), verify one sender address, create an API key, and set `SENTINEL_BREVO_API_KEY` and `SENTINEL_SMTP_FROM` (that verified address). The sign-in page then offers "Email me a code" to anyone, and each new address gets a read-only viewer account.

## Limits to know

- A free Space sleeps after about two days with no visitors and takes a minute or so to wake; the data is restored at each start.
- The Space repository, including `bundle.zip`, is public if the Space is public. It holds results computed from two public research datasets, no raw flows, users or passwords.
- Run one copy only: rate limits and lockouts are kept in memory.
- Uploading very large new datasets through a free Space may hit its time limits.
