@echo off
:menu
cls
echo =====================================================================
echo                🛒 RETAIL-EYE AUDITING SYSTEM CONTROL MENU
echo =====================================================================
echo  🔑 Default Login Credentials:
echo     Username: admin
echo     Password: admin
echo =====================================================================
echo [1] Start Application (Local server + Docker database)
echo [2] Stop Database Container (Docker down)
echo [3] Run Database Migrations (Local)
echo [4] Run Automated Test Suite (Local)
echo [5] Create Django Superuser (Local)
echo [6] View Database Container Logs
echo [7] Exit
echo =====================================================================
set /p choice="Enter option [1-7]: "

if "%choice%"=="1" (
    echo.
    echo --^> Starting database container in Docker...
    docker-compose up -d db
    echo.
    echo --^> Running Django database migrations...
    pushd retail_audit_django
    venv\Scripts\python.exe manage.py makemigrations
    venv\Scripts\python.exe manage.py migrate
    popd
    echo.
    echo --^> Starting Django local server in a new window...
    start "Retail-Eye Web Server" cmd /k "cd retail_audit_django && venv\Scripts\python.exe manage.py runserver 8000"
    echo.
    echo --^> Waiting for server to initialize...
    timeout /t 2 >nul
    echo --^> Opening application in default browser...
    start http://localhost:8000
    echo --^> Application is running at http://localhost:8000
    echo.
    echo =====================================================================
    echo  🔑 Login Credentials:
    echo     Username: admin
    echo     Password: admin
    echo =====================================================================
    echo.
    pause
    goto menu
)
if "%choice%"=="2" (
    echo.
    echo --^> Stopping database container...
    docker-compose down
    echo.
    pause
    goto menu
)
if "%choice%"=="3" (
    echo.
    echo --^> Running Django database migrations...
    pushd retail_audit_django
    venv\Scripts\python.exe manage.py makemigrations
    venv\Scripts\python.exe manage.py migrate
    popd
    echo.
    pause
    goto menu
)
if "%choice%"=="4" (
    echo.
    echo --^> Running Django test suite...
    pushd retail_audit_django
    venv\Scripts\python.exe manage.py test audit_app
    popd
    echo.
    pause
    goto menu
)
if "%choice%"=="5" (
    echo.
    echo --^> Creating Django Superuser...
    pushd retail_audit_django
    venv\Scripts\python.exe manage.py createsuperuser
    popd
    echo.
    pause
    goto menu
)
if "%choice%"=="6" (
    echo.
    echo --^> Streaming database logs... (Press Ctrl+C to stop logs stream)
    echo.
    docker-compose logs -f db
    goto menu
)
if "%choice%"=="7" (
    exit /b
)

echo Invalid choice, try again.
pause
goto menu
