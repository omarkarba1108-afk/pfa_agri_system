@echo off
echo ========================================
echo PFA Project - Intelligent Agricultural System
echo ========================================
echo.
echo This script helps you start the project.
echo.

:menu
echo Select an option:
echo 1. Start with Docker Compose (Recommended)
echo 2. Start API only
echo 3. Start Dashboard only
echo 4. Start both API and Dashboard
echo 5. Check project status
echo 6. View run guide
echo 7. Exit
echo.
set /p choice="Enter choice (1-7): "

if "%choice%"=="1" goto docker
if "%choice%"=="2" goto api
if "%choice%"=="3" goto dashboard
if "%choice%"=="4" goto both
if "%choice%"=="5" goto status
if "%choice%"=="6" goto guide
if "%choice%"=="7" goto exit

echo Invalid choice. Please try again.
echo.
goto menu

:docker
echo.
echo Starting with Docker Compose...
echo This will start all services: API, Dashboard, Worker, and Simulator
echo.
docker-compose up
goto exit

:api
echo.
echo Starting API...
echo API will run on http://localhost:8000
echo.
cd api
python main.py
goto exit

:dashboard
echo.
echo Starting Dashboard...
echo Dashboard will open at http://localhost:8501
echo.
cd dashboard
streamlit run app.py
goto exit

:both
echo.
echo Starting both API and Dashboard...
echo.
echo Starting API in new window...
start cmd /k "cd /d %cd%\api && python main.py"
timeout /t 3 /nobreak >nul
echo.
echo Starting Dashboard in new window...
start cmd /k "cd /d %cd%\dashboard && streamlit run app.py"
echo.
echo Both services started!
echo - API: http://localhost:8000
echo - Dashboard: http://localhost:8501
goto exit

:status
echo.
echo Checking project status...
echo.
echo Testing API health...
curl -s http://localhost:8000/health || echo "API is not running or unreachable"
echo.
echo Testing Dashboard...
curl -s http://localhost:8501 | findstr "<title>" || echo "Dashboard is not running or unreachable"
echo.
echo Checking Python dependencies...
pip list | findstr plotly || echo "Plotly not installed. Run: pip install plotly"
pip list | findstr streamlit-autorefresh || echo "streamlit-autorefresh not installed. Run: pip install streamlit-autorefresh"
echo.
goto menu

:guide
echo.
echo Opening run guide...
start "" "RUN_GUIDE.md"
echo.
goto menu

:exit
echo.
echo Thank you for using PFA Project!
echo.
pause