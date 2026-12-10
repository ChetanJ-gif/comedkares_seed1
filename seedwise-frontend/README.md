# Seedwise frontend

Next.js frontend for the Seedwise API.

## Run

Requires Node.js 20.9 or newer.

```powershell
npm ci
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000"
npm run dev
```

Open http://localhost:3000. Start the backend in a separate terminal first. For a production build, set `NEXT_PUBLIC_API_URL` to the public backend URL before running `npm run build` and `npm start`.
