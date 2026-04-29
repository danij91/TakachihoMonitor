@echo off
cd /d "%~dp0"

if "%1"=="set"     python check.py set %2 %3 %4
if "%1"=="status"  python check.py status
if "%1"=="alarm"   python check.py alarm
if "%1"=="start"   python monitor.py

if "%1"=="" (
  echo.
  echo  사용법:
  echo    boat set 2026-05-08              날짜 설정
  echo    boat set 2026-05-08 09:00        날짜 + 시각
  echo    boat set 2026-05-08 09:00 12:00  날짜 + 시간범위
  echo    boat status                      예약현황 확인
  echo    boat alarm                       알림 테스트
  echo    boat start                       모니터링 시작
  echo.
)
