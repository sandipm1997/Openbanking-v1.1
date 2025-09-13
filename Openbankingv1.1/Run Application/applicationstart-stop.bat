@echo off
cd /d "C:\Users\Administrator\Desktop\Openbankingv1.1\Code\Application-Code"

if not exist "C:\Users\Administrator\Desktop\Openbankingv1.1\logs" (
    mkdir "C:\Users\Administrator\Desktop\Openbankingv1.1\logs"
)

start "" uvicorn main:app --host 0.0.0.0 --port 5001 --reload >> "C:\Users\Administrator\Desktop\Openbankingv1.1\logs\application.log" 2>&1
