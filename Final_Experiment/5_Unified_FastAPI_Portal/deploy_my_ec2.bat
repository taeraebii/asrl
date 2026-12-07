@echo off
chcp 65001 > nul
setlocal

set "EC2_HOST=16.179.28.173"
set "EC2_USER=ubuntu"
set "SSH_KEY=%USERPROFILE%\.ssh\coldchain-key.pem"
set "REPO_ROOT=%~dp0..\.."

echo ==========================================================
echo   ColdChain Portal - GitHub Push & AWS EC2 Deploy
echo ==========================================================
echo.

cd /d "%REPO_ROOT%"

git status --short
echo.
set /p COMMIT_MSG="커밋 메시지를 입력하세요 (그냥 엔터치면 'update portal'): "
if "%COMMIT_MSG%"=="" set "COMMIT_MSG=update portal"

echo.
echo [1/3] GitHub(taeraebii/asrl)에 변경사항 커밋 및 푸시 중...
git add -A
git diff --cached --quiet
if %errorlevel% neq 0 (
    git commit -m "%COMMIT_MSG%"
) else (
    echo 변경된 로컬 파일이 없어 기존 커밋으로 바로 배포합니다.
)
git push origin main
if %errorlevel% neq 0 (
    echo [오류] git push에 실패했습니다.
    pause
    exit /b 1
)

echo.
echo [2/3] AWS EC2(%EC2_HOST%)에 최신 코드 반영 및 서버 재시작 중...
ssh -i "%SSH_KEY%" -o StrictHostKeyChecking=accept-new %EC2_USER%@%EC2_HOST% "cd ~/asrl && git fetch origin main && git reset --hard origin/main && sudo systemctl restart coldchain-portal && sleep 2 && systemctl is-active coldchain-portal"
if %errorlevel% neq 0 (
    echo [오류] EC2 배포 중 문제가 발생했습니다.
    pause
    exit /b 1
)

echo.
echo [3/3] 홈페이지 응답 확인 중...
curl.exe -sS -o NUL -w "HTTP 응답 코드: %%{http_code}\n" --connect-timeout 8 http://%EC2_HOST%:8080/
echo.
echo ==========================================================
echo   배포 완료! 아래 주소에서 수정된 홈페이지를 확인하세요:
echo   http://%EC2_HOST%:8080
echo ==========================================================
pause
