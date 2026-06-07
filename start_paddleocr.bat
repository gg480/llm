@echo off
REM PaddleOCR Serving 启动脚本 - 用于开机自启
cd /d %~dp0
call .\paddleocr-env\Scripts\Activate.bat
paddlex --serve --pipeline OCR --port 9435
