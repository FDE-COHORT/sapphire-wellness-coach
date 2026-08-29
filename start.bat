@echo off
echo ========================================
echo Sapphire Wellness Coach - Starting...
echo ========================================
echo.

REM Check if virtual environment exists
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
    echo.
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat
echo.

REM Install/Update dependencies
echo Installing dependencies...
pip install -r requirements.txt
echo.

REM Check if Ollama is running
echo Checking Ollama status...
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Ollama is not running!
    echo Please start Ollama before using the wellness coach.
    echo Download from: https://ollama.ai/
    echo.
    echo After installing, run: ollama pull llama2
    echo.
    pause
    exit /b 1
)
echo Ollama is running!
echo.

REM Start the FastAPI server
echo Starting Sapphire Wellness Coach API...
echo API will be available at: http://localhost:8004
echo API Documentation: http://localhost:8004/docs
echo.
echo Press Ctrl+C to stop the server
echo.

python main.py

@REM Made with Bob
