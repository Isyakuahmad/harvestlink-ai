# Running HarvestLink AI on a free web host (Render)

`deploy/hosted/Dockerfile` runs the web app and the background worker in one container.
It needs 512 MB of memory and works on Render's free web service.

## Setup

1. Sign in at render.com with GitHub. Choose **New, Web Service**, then pick this repository.
2. Settings: **Branch** `production`, **Language** Docker, **Dockerfile Path**
   `./deploy/hosted/Dockerfile`, **Instance type** Free.
3. Under **Environment**, add:

   | Name | Value |
   |---|---|
   | `SECRET_KEY` | 64 random characters |
   | `ADMIN_EMAIL` | the administrator login |
   | `ADMIN_PASSWORD` | 12 or more characters |
   | `DEMO_PASSWORD` | 12 or more characters; used for the demo accounts |
   | `AI_API_KEY` | your Gemini key (optional) |

4. Deploy. When it is live, open `https://<service>.onrender.com/dashboard`.

## Demo data

When `DEMO_PASSWORD` is set, every start creates two farmers (55 and 30 tonnes of maize),
one buyer needing 100 tonnes, all approved. Sign in as `farmer1@example.com`,
`farmer2@example.com` or `buyer@example.com`. Result: 85 of 100 tonnes found.

## Limits of the free plan

- The service sleeps after 15 minutes without visits and takes about a minute to wake.
- Local files are lost on restart or redeploy, so the database is rebuilt and only the
  demo data comes back. Do not enter real farmers' data.
- Render may restart a free service at any time.
