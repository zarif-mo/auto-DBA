# CORS Configuration

AutoDBA uses an explicit origin allowlist. Development defaults permit the Vite origins `http://localhost:5173` and `http://127.0.0.1:5173`; Docker serves frontend and API through the same Nginx origin and normally does not require browser CORS.

Configure additional origins as a JSON environment value:

```env
CORS_ORIGINS=["https://autodba.example.com"]
```

Never use a wildcard origin in production. The production Compose overlay derives its single allowed origin from `PUBLIC_ORIGIN`.

To verify a development preflight:

```sh
curl -i -X OPTIONS http://localhost:8000/api/v1/analyses \
  -H "Origin: http://localhost:5173" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: Authorization,Content-Type"
```

The response should name the requesting origin and allow the requested method and headers. A missing allow-origin header normally means the exact scheme, host, or port is absent from `CORS_ORIGINS`; restart the backend after changing environment settings.
