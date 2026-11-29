# Urlquo Frontend

React 19 + Vite 8 SPA for Urlquo. See the repo-root [README.md](../README.md) and [DEPLOYMENT.md](../DEPLOYMENT.md).

```bash
npm install
cp .env.example .env   # VITE_API_BASE_URL=http://localhost:8000/api
npm run dev            # http://localhost:5173
npm run build
```

Pages: `/` dashboard, `/links/:id` link analytics, `/login`, `/register`, `/s/:code` public seller page, `/p/:code` password unlock page.
