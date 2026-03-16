@echo off
cd /d "%~dp0"
if "%~1"=="" (
    echo 使い方: run_cli.bat ^<ソースフォルダ^> [オプション]
    echo.
    echo 例:
    echo   run_cli.bat "C:\Photos" --dry-run
    echo   run_cli.bat "C:\Photos" -o "D:\output"
    echo   run_cli.bat "C:\Photos" -o "D:\output" -v
    echo.
    echo オプション:
    echo   -o, --output     出力先フォルダ (デフォルト: ./output)
    echo   --dry-run        プレビューのみ
    echo   --skip-camera    カメラ別フォルダをスキップ
    echo   -v, --verbose    詳細ログ
    pause
    exit /b
)
python main.py %*
pause
