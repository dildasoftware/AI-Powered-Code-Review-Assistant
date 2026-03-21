@echo off
setlocal
echo ==========================================================
3: echo 🦉 CodeReview AI - GitHub Yukleme Yardımcısı
echo ==========================================================
5: 
echo [*] Yerel Git deposu kontrol ediliyor...
if not exist .git (
    echo [!] Hata: Git deposu bulunamadı.
    pause
    exit /b
)

echo [+] Hazırlıklar tamam. 
echo [!] Lütfen GitHub'da "AI-Powered-Code-Review-Assistant" adında bir depo (repository) oluşturun.
echo [!] Ardından oluşturduğunuz deponun HTTPS linkini buraya yapıştırın.
echo (Örn: https://github.com/dildasoftware/AI-Powered-Code-Review-Assistant.git)
echo.

set /p repo_url="🔗 Repo URL: "

if "%repo_url%"=="" (
    echo [!] Hata: URL boş olamaz.
    pause
    exit /b
)

echo.
echo [*] Uzak sunucu (remote origin) ayarlanıyor...
git remote add origin %repo_url% >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Not: Remote zaten tanımlı olabilir, güncelleniyor...
    git remote set-url origin %repo_url%
)

echo [*] Dosyalar yükleniyor (Pushing)...
git push -u origin master

if %errorlevel% neq 0 (
    echo.
    echo [!] Yükleme başarısız oldu. Lütfen şunları kontrol edin:
    echo 1. GitHub'a giriş yaptınız mı?
    echo 2. Doğru URL'yi mi girdiniz?
    echo 3. Depoyu oluştururken "Initialize with README" seçeneğini işaretlediniz mi? (İşaretlememiş olmalısınız)
) else (
    echo.
    echo ==========================================================
    echo [+++] TEBRİKLER! Projeniz başarıyla GitHub'a yüklendi!
    echo [+++] GitHub Profili: https://github.com/dildasoftware
    echo ==========================================================
)

pause
