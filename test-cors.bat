@echo off
REM CORS Test Script (Windows)
REM Verifies that backend accepts requests from frontend

setlocal enabledelayedexpansion

set BACKEND_URL=http://localhost:8000
set FRONTEND_ORIGIN=http://localhost:5173

echo.
echo Checking CORS configuration...
echo Backend: %BACKEND_URL%
echo Frontend Origin: %FRONTEND_ORIGIN%
echo.

REM Test 1: Health check
echo 1. Testing backend health endpoint...
curl -s %BACKEND_URL%/api/v1/health >nul 2>&1
if %errorlevel% equ 0 (
    echo [OK] Backend is running
) else (
    echo [FAIL] Backend is not responding
    echo Start backend: uvicorn app.main:app --reload --port 8000
    exit /b 1
)

REM Test 2: CORS headers
echo.
echo 2. Testing CORS headers...
echo.
echo Using curl to check CORS response headers:
echo.
curl -i -H "Origin: %FRONTEND_ORIGIN%" ^
     -H "Access-Control-Request-Method: GET" ^
     -H "Access-Control-Request-Headers: Content-Type" ^
     -X OPTIONS %BACKEND_URL%/api/v1/analyses

echo.
echo.
echo Look for the following headers in the response:
echo   - Access-Control-Allow-Origin: http://localhost:5173
echo   - Access-Control-Allow-Methods: *
echo   - Access-Control-Allow-Headers: *
echo.

if errorlevel 1 (
    echo [FAIL] curl command failed - make sure curl is installed
    exit /b 1
)

echo [OK] CORS test completed
echo.
echo Next steps:
echo   1. Start backend:  cd backend ^&^& uvicorn app.main:app --reload --port 8000
echo   2. Start frontend: cd frontend ^&^& npm run dev
echo   3. Open http://localhost:5173 in browser
echo   4. Check DevTools ^(F12^) Network tab for API calls
