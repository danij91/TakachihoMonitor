#!/usr/bin/env python3
"""
타카치호 보트 예약 모니터링 스크립트
원하는 날짜/시간에 빈자리 생기면 Windows 알림 + ntfy.sh(아이폰) 알림

설정: config.json 파일 수정
실행: python monitor.py
"""

import urllib.request
import urllib.parse
import http.cookiejar
import re
import json
import time
import sys
import os
import platform
from datetime import datetime, timedelta

# ─── 설정 파일 로드 ────────────────────────────────────────────────────────────
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

def load_config():
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return json.load(f)

# ─── 알림 ─────────────────────────────────────────────────────────────────────
def notify_windows(title: str, message: str):
    """Windows 토스트 알림"""
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message,
            app_name="타카치호 보트 모니터",
            timeout=15,
        )
    except ImportError:
        # plyer 없으면 PowerShell fallback
        import subprocess
        ps = (
            f'[System.Reflection.Assembly]::LoadWithPartialName("System.Windows.Forms") | Out-Null;'
            f'$n = New-Object System.Windows.Forms.NotifyIcon;'
            f'$n.Icon = [System.Drawing.SystemIcons]::Information;'
            f'$n.Visible = $true;'
            f'$n.ShowBalloonTip(10000, "{title}", "{message}", [System.Windows.Forms.ToolTipIcon]::Info);'
            f'Start-Sleep -Seconds 11; $n.Visible = $false'
        )
        subprocess.Popen(["powershell", "-WindowStyle", "Hidden", "-Command", ps])
    except Exception as e:
        print(f"[Windows 알림 오류] {e}")

def notify_ntfy(topic: str, title: str, message: str):
    """ntfy.sh 푸시 알림 - 아이폰/안드로이드 앱에서 수신"""
    if not topic:
        return
    try:
        data = message.encode("utf-8")
        req = urllib.request.Request(
            f"https://ntfy.sh/{topic}",
            data=data,
            headers={
                "Title": title,
                "Priority": "urgent",
                "Tags": "boat,calendar",
            },
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print(f"[ntfy 오류] {e}")

def send_alert(title: str, message: str, config: dict):
    """모든 설정된 채널로 알림 발송"""
    print(f"\n*** 알림: {title}\n   {message}\n")
    notify_windows(title, message)
    ntfy_topic = config.get("ntfy_topic", "")
    if ntfy_topic:
        notify_ntfy(ntfy_topic, title, message)

# ─── API ──────────────────────────────────────────────────────────────────────
SITE_URL = "https://eipro.jp/takachiho1"

def create_session():
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"),
        ("Accept-Language", "ja,en;q=0.9"),
    ]
    return opener

def get_action_token(opener) -> str:
    resp = opener.open(f"{SITE_URL}/eventCalendars/index")
    html = resp.read().decode("utf-8")
    match = re.search(r'name="action_token"[^>]*value="([^"]+)"', html)
    if not match:
        raise RuntimeError("action_token을 찾을 수 없음. 사이트 구조가 변경됐을 수 있습니다.")
    return match.group(1)

def fetch_slots(opener, token: str, start_date: str, end_date: str) -> list:
    """특정 기간의 예약 슬롯 목록 반환"""
    params = urllib.parse.urlencode({
        "_method": "POST",
        "action_token": token,
        "data[conds][ServiceView][max_session_dateOver]": start_date,
        "data[conds][ServiceView][min_session_dateUnder]": end_date,
        "calendar_view_name": "agendaWeek",
        "calendar_type": "",
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{SITE_URL}/eventCalendars/search",
        data=params,
        headers={
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    resp = opener.open(req, timeout=15)
    result = json.loads(resp.read().decode("utf-8"))
    return result.get("results", [])

def is_available(slot: dict) -> bool:
    return not slot.get("is_full") and slot.get("reserve_possible")

def slot_summary(slot: dict) -> str:
    start = slot.get("start", "")
    remain = slot.get("order_remain_amount", "?")
    # "2026-05-15T09:00:00+09:00" → "5/15 09:00"
    try:
        dt = datetime.fromisoformat(start)
        label = f"{dt.month}/{dt.day} {dt.strftime('%H:%M')}"
    except Exception:
        label = start
    return f"{label} (남은자리: {remain})"

# ─── 감시 대상 날짜 매칭 ──────────────────────────────────────────────────────
def matches_target(slot: dict, targets: list) -> bool:
    """
    targets 형식:
      {"date": "2026-05-15"}                    → 해당 날 모든 시간
      {"date": "2026-05-15", "time": "09:00"}   → 특정 시간
      {"date": "2026-05-15", "time_range": ["08:00", "12:00"]}  → 시간대 범위
    """
    start_str = slot.get("start", "")
    try:
        dt = datetime.fromisoformat(start_str)
    except Exception:
        return False

    slot_date = dt.strftime("%Y-%m-%d")
    slot_time = dt.strftime("%H:%M")

    for t in targets:
        target_date = t.get("date", "")
        if target_date and slot_date != target_date:
            continue
        # 날짜 일치
        if "time" in t:
            if slot_time == t["time"]:
                return True
        elif "time_range" in t:
            t_from, t_to = t["time_range"]
            if t_from <= slot_time <= t_to:
                return True
        else:
            # 날짜만 지정 → 모든 시간대
            return True
    return False

# ─── 날짜 범위 계산 ────────────────────────────────────────────────────────────
def get_date_ranges(targets: list, lookahead_days: int = 14) -> list:
    """
    감시 대상 날짜를 포함하는 주(week) 범위 리스트 반환
    예약 가능 기간(2주 전부터) 바깥은 제외
    """
    today = datetime.now().date()
    max_date = today + timedelta(days=lookahead_days)

    ranges = set()
    for t in targets:
        try:
            target_date = datetime.strptime(t["date"], "%Y-%m-%d").date()
        except Exception:
            continue
        if target_date < today or target_date > max_date:
            continue
        # 해당 날짜가 포함된 주의 월요일 기준
        week_start = target_date - timedelta(days=target_date.weekday())
        week_end = week_start + timedelta(days=7)
        ranges.add((str(week_start), str(week_end)))

    return sorted(ranges)

# ─── 메인 루프 ────────────────────────────────────────────────────────────────
def main():
    config = load_config()
    targets = config.get("targets", [])
    interval = config.get("check_interval_seconds", 300)
    lookahead = config.get("lookahead_days", 14)

    if not targets:
        print("config.json의 targets가 비어 있습니다. 감시할 날짜를 설정하세요.")
        sys.exit(1)

    print("=" * 60)
    print("타카치호 보트 예약 모니터링 시작")
    print(f"감시 대상: {len(targets)}개 날짜/시간")
    print(f"체크 간격: {interval}초 ({interval//60}분)")
    ntfy_topic = config.get("ntfy_topic", "")
    if ntfy_topic:
        print(f"ntfy 알림: https://ntfy.sh/{ntfy_topic}")
    else:
        print("ntfy 알림: 설정 안 됨 (Windows 알림만)")
    print("=" * 60)
    for t in targets:
        desc = t.get("date", "")
        if "time" in t:
            desc += f" {t['time']}"
        elif "time_range" in t:
            desc += f" {t['time_range'][0]}~{t['time_range'][1]}"
        print(f"  - {desc}")
    print()

    already_notified = set()  # 중복 알림 방지
    check_count = 0

    while True:
        check_count += 1
        now = datetime.now().strftime("%H:%M:%S")
        date_ranges = get_date_ranges(targets, lookahead)

        if not date_ranges:
            print(f"[{now}] 예약 가능 기간 내 감시 대상 없음 (2주 후 날짜는 아직 예약 불가)")
            time.sleep(interval)
            continue

        try:
            opener = create_session()
            token = get_action_token(opener)
            found_available = []

            for week_start, week_end in date_ranges:
                slots = fetch_slots(opener, token, week_start, week_end)
                for slot in slots:
                    if not matches_target(slot, targets):
                        continue
                    if not is_available(slot):
                        continue
                    slot_key = slot.get("start", "") + slot.get("session_id", "")
                    if slot_key not in already_notified:
                        found_available.append(slot)
                        already_notified.add(slot_key)

            if found_available:
                summaries = "\n".join(f"  · {slot_summary(s)}" for s in found_available)
                msg = f"예약 가능 슬롯 {len(found_available)}개 발견!\n{summaries}"
                send_alert("🚤 타카치호 보트 빈자리!", msg, config)
                print(f"[{now}] ✅ 예약 가능 슬롯 {len(found_available)}개 발견!")
                for s in found_available:
                    print(f"       → {slot_summary(s)}")
                    print(f"         예약 URL: {SITE_URL}/eventCalendars/index")
            else:
                print(f"[{now}] 체크 #{check_count} - 감시 날짜 모두 만석")

        except Exception as e:
            print(f"[{now}] 오류: {e}")
            # 오류 시 세션 재생성 후 재시도

        time.sleep(interval)


if __name__ == "__main__":
    main()
