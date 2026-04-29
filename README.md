# 타카치호 보트 예약 모니터링

빈자리 생기면 Windows 알림 + 아이폰 알림을 보내주는 모니터링 툴

---

## 설치 (최초 1회)

### 1. Python 설치
https://www.python.org/downloads/ 에서 다운로드 후 설치
> 설치 시 **"Add Python to PATH"** 체크 필수

### 2. 패키지 설치
```
pip install plyer
```

### 3. 파일 배치
이 폴더(TakachihoMonitor)를 원하는 위치에 저장

---

## 사용법

cmd에서 이 폴더로 이동 후 아래 명령어 사용

### 날짜 설정
```
boat set 2026-05-08              아무 시간대나
boat set 2026-05-08 09:00        특정 시각만
boat set 2026-05-08 09:00 12:00  시간 범위 지정
```

### 예약현황 확인
```
boat status
```

### 알림 테스트
```
boat alarm
```

### 모니터링 시작 (1분마다 자동 체크)
```
boat start
```
빈자리 생기면 Windows 알림 팝업 + 아이폰 알림(설정한 경우)

---

## 아이폰 알림 설정 (선택)

1. 아이폰 App Store에서 **ntfy** 앱 설치
2. 앱에서 구독할 토픽 이름 정하기 (예: `takachiho-홍길동`)
3. 앱에서 해당 토픽 구독
4. `config.json` 열어서 `ntfy_topic` 수정
   ```json
   "ntfy_topic": "takachiho-홍길동"
   ```

---

## 파일 구성

```
TakachihoMonitor/
├── boat.bat      명령어 진입점
├── monitor.py    모니터링 메인 스크립트
├── check.py      상태 확인 / 날짜 설정 / 알림 테스트
├── config.json   설정 파일 (날짜, 알림 토픽 등)
└── README.md     이 파일
```

---

## config.json 설명

```json
{
  "check_interval_seconds": 60,   // 체크 간격 (초)
  "lookahead_days": 14,           // 예약 가능 기간 (사이트 기준 2주)
  "ntfy_topic": "",               // 아이폰 알림 토픽 (선택)
  "targets": [
    { "date": "2026-05-08" }      // 감시할 날짜
  ]
}
```
