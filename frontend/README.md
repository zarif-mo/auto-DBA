# AutoDBA Frontend

Vue 3 + TypeScript + Vite frontend for the AutoDBA dashboard.

## Development

```bash
npm install
npm run dev
```

## Build

```bash
npm run build
```

## Quality gates

```bash
npm run lint
npm run format:check
npm run typecheck
npm run test -- --run
npx playwright install chromium
npm run e2e
```

The production image serves the built single-page application with unprivileged Nginx. API requests use same-origin `/api/v1` paths.
