@echo off
chcp 65001 >nul
setlocal

echo ==================================================
echo   宏勳老師物流天地 — 一鍵建置與推送至 GitHub
echo ==================================================
echo.

REM 若本腳本放在專案根目錄，請將 free-site 改成你的 _build.py 所在資料夾
if exist "free-site\_build.py" (
    echo [1/3] 執行 free-site\_build.py 重新產生靜態網頁...
    pushd free-site
    python _build.py
    if errorlevel 1 (
        popd
        echo [錯誤] _build.py 執行失敗，請檢查上方訊息。
        pause
        exit /b 1
    )
    popd
) else if exist "_build.py" (
    echo [1/3] 執行 _build.py 重新產生靜態網頁...
    python _build.py
    if errorlevel 1 (
        echo [錯誤] _build.py 執行失敗，請檢查上方訊息。
        pause
        exit /b 1
    )
) else (
    echo [1/3] 未偵測到 _build.py，略過建置步驟，直接同步檔案。
)

echo.
echo [2/3] 加入變更並建立 Commit...
git status -s
git add .

set "NOW=%date% %time:~0,5%"
git diff --cached --quiet
if errorlevel 1 (
    git commit -m "Update blog (%NOW%)"
) else (
    echo 沒有偵測到新的檔案變更，無需提交。
    pause
    exit /b 0
)

echo.
echo [3/3] 推送至 GitHub（Cloudflare Pages 將自動部署）...
git push
if errorlevel 1 (
    echo [錯誤] git push 失敗，請確認網路連線或 GitHub 登入狀態。
    pause
    exit /b 1
)

echo.
echo [完成] 已成功推送！約 30~60 秒後 sanmu007.pages.dev 就會自動更新。
pause
