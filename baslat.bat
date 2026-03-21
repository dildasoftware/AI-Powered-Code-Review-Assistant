@echo off
setlocal
echo ==========================================================
echo 🚀 CodeReview AI - Cloud IDE Baslatiliyor...
echo ==========================================================

:: 1. Temizlik
echo [*] Eski surecler temizleniyor...
taskkill /f /im node.exe >nul 2>&1
taskkill /f /im python.exe >nul 2>&1

:: 2. Docker Kontrolu
echo [*] Docker durumu kontrol ediliyor...
docker ps >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] UYARI: Docker calismiyor! Terminal ozelligi devre disi kalabilir.
    echo [!] Lutfen Docker Desktop'i baslatin.
) else (
    echo [+] Docker hazir.
)

:: 3. Backend Baslatma
echo [*] Backend (Python/FastAPI) baslatiliyor...
cd backend
start /b cmd /c "uvicorn app.main:app --host 0.0.0.0 --port 8000"
cd ..

:: 4. Frontend Baslatma
echo [*] Frontend (Vite/React) baslatiliyor...
cd frontend
start /b cmd /c "npm run dev"
cd ..

echo ==========================================================
echo [+] Sistem Hazir!
echo [+] Backend: http://localhost:8000
echo [+] Frontend: http://localhost:3000
echo ==========================================================
echo [Not] Bu pencereyi kapatirsaniz servisler calismaya devam eder.
echo [Durdurmak icin] PC'nizdeki node ve python islemlerini sonlandirin.
pause
