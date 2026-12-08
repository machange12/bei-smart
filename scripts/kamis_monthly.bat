@echo off
rem Monthly KAMIS pull. KAMIS blocks GitHub Actions runners, so this runs on the laptop
rem via Task Scheduler ("BeiSmart KAMIS monthly"). Works in its own clone so it never
rem touches uncommitted work in the main working tree. Commits only the KAMIS prices and the diesel price.
setlocal
set "BASE=%LOCALAPPDATA%\bei-smart-kamis"
set "REPO=%BASE%\repo"
set "LOG=%BASE%\kamis_monthly.log"
set "PY=C:\Users\matew\OneDrive\Documents\capstone\bei-smart\venv\Scripts\python.exe"
set "URL=https://machange12@github.com/machange12/bei-smart.git"
set "PYTHONIOENCODING=utf-8"
set "GIT_TERMINAL_PROMPT=0"
if not exist "%BASE%" mkdir "%BASE%"
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set "TODAY=%%d"

call :log "=== start"
if not exist "%REPO%\.git" (
  call :log "cloning"
  git clone "%URL%" "%REPO%" >> "%LOG%" 2>&1 || goto fail
)
cd /d "%REPO%" || goto fail
git remote set-url origin "%URL%" >> "%LOG%" 2>&1
git checkout main >> "%LOG%" 2>&1 || goto fail
git checkout -- data/raw/kamis_prices.csv app/data/diesel_pump.csv >> "%LOG%" 2>&1
git pull --rebase origin main >> "%LOG%" 2>&1 || goto fail

rem Avast Web Shield re-signs HTTPS with its own root, which Windows trusts but certifi
rem does not -> CERTIFICATE_VERIFY_FAILED. Rebuild a bundle (certifi + Windows roots) each run.
set "CA=%BASE%\ca-bundle.pem"
"%PY%" -c "import certifi,shutil;shutil.copy(certifi.where(),r'%CA%')" >> "%LOG%" 2>&1 || goto fail
powershell -NoProfile -Command "Get-ChildItem Cert:\LocalMachine\Root,Cert:\CurrentUser\Root | ForEach-Object { '-----BEGIN CERTIFICATE-----'; [Convert]::ToBase64String($_.RawData,'InsertLineBreaks'); '-----END CERTIFICATE-----' } | Add-Content -Encoding ascii '%CA%'" >> "%LOG%" 2>&1 || goto fail
set "REQUESTS_CA_BUNDLE=%CA%"

call :log "scraping"
"%PY%" scripts\scrape_kamis.py --discover --months-back 3 --workers 6 --max-minutes 40 >> "%LOG%" 2>&1 || goto fail

rem EPRA is reachable from Kenya; a failed diesel fetch must not cost the KAMIS pull.
call :log "diesel"
"%PY%" scripts\fetch_diesel.py >> "%LOG%" 2>&1 || call :log "diesel fetch failed (kept last month's)"

set "FILES=data/raw/kamis_prices.csv app/data/diesel_pump.csv"
rem diesel_pump.csv only exists once farmer-ux is merged; add what is there
for %%f in (%FILES%) do if exist "%%f" git add "%%f" >> "%LOG%" 2>&1
git diff --cached --quiet -- %FILES%
if not errorlevel 1 (
  call :log "no change in KAMIS or diesel prices"
  goto done
)
git commit -m "data: KAMIS + diesel monthly pull %TODAY%" >> "%LOG%" 2>&1 || goto fail
git push origin main >> "%LOG%" 2>&1 || goto fail
call :log "pushed"

:done
call :log "=== ok"
exit /b 0

:fail
call :log "=== FAILED (errorlevel %errorlevel%)"
exit /b 1

:log
echo [%date% %time%] %~1>> "%LOG%"
exit /b 0
