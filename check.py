#!/usr/bin/env python3
"""
사용법:
  python check.py set 2026-05-08          - 감시 날짜 설정
  python check.py set 2026-05-08 09:00    - 날짜 + 특정 시각 설정
  python check.py set 2026-05-08 09:00 12:00  - 날짜 + 시간 범위 설정
  python check.py status                  - 설정된 날짜 예약현황 확인
  python check.py alarm                   - 알림 테스트
"""

import sys
import json
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from monitor import create_session, get_action_token, fetch_slots, notify_windows, notify_ntfy, load_config, CONFIG_FILE


def save_config(config: dict):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def cmd_set(args: list):
    if not args:
        print("날짜를 입력하세요. 예: python check.py set 2026-05-08")
        return

    date_str = args[0]
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        print(f"날짜 형식 오류: {date_str}  (올바른 형식: YYYY-MM-DD)")
        return

    target = {"date": date_str}

    if len(args) == 2:
        target["time"] = args[1]
    elif len(args) >= 3:
        target["time_range"] = [args[1], args[2]]

    config = load_config()
    config["targets"] = [target]
    save_config(config)

    desc = date_str
    if "time" in target:
        desc += f" {target['time']}"
    elif "time_range" in target:
        desc += f" {target['time_range'][0]}~{target['time_range'][1]}"
    print(f"설정 완료: {desc}")


def cmd_status():
    config = load_config()
    targets = config.get("targets", [])
    if not targets:
        print("설정된 날짜가 없습니다. 먼저 날짜를 설정하세요:")
        print("  python check.py set 2026-05-08")
        return

    for target in targets:
        date_str = target.get("date", "")
        try:
            target_dt = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            print(f"잘못된 날짜: {date_str}")
            continue

        desc = date_str
        if "time" in target:
            desc += f" {target['time']}"
        elif "time_range" in target:
            desc += f" {target['time_range'][0]}~{target['time_range'][1]}"
        print(f"{desc} 예약현황 조회 중...\n")

        week_start = target_dt - timedelta(days=target_dt.weekday())
        week_end = week_start + timedelta(days=7)

        opener = create_session()
        token = get_action_token(opener)
        slots = fetch_slots(opener, token, str(week_start.date()), str(week_end.date()))

        day_slots = [s for s in slots if s.get("start", "").startswith(date_str)]
        if not day_slots:
            print(f"  슬롯 없음 (휴일이거나 예약 기간 전)\n")
            continue

        # 시간 필터 적용
        if "time" in target:
            filtered = [s for s in day_slots if datetime.fromisoformat(s["start"]).strftime("%H:%M") == target["time"]]
        elif "time_range" in target:
            t_from, t_to = target["time_range"]
            filtered = [s for s in day_slots if t_from <= datetime.fromisoformat(s["start"]).strftime("%H:%M") <= t_to]
        else:
            filtered = day_slots

        available = [s for s in filtered if not s.get("is_full") and s.get("reserve_possible")]
        full = [s for s in filtered if s.get("is_full")]
        not_started = [s for s in filtered if not s.get("is_reserve_started")]

        print(f"  {'시간':<8} {'상태':<12} {'남은자리'}")
        print("  " + "-" * 32)
        for s in filtered:
            dt = datetime.fromisoformat(s["start"])
            time_str = dt.strftime("%H:%M")

            if not s.get("is_reserve_started"):
                status = "예약미시작"
                remain = "-"
            elif s.get("is_full"):
                status = "만석"
                remain = "0"
            elif s.get("reserve_possible"):
                status = "예약가능 ✅"
                remain = s.get("order_remain_amount", "?")
            else:
                status = "마감"
                remain = s.get("order_remain_amount", "-")

            print(f"  {time_str:<8} {status:<14} {remain}")

        print()
        print(f"  전체 {len(filtered)}개  |  예약가능 {len(available)}개  |  만석 {len(full)}개  |  미시작 {len(not_started)}개\n")


def cmd_alarm():
    config = load_config()
    targets = config.get("targets", [])
    date_str = targets[0]["date"] if targets else "5/8"
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        label = f"{dt.month}/{dt.day}"
    except Exception:
        label = date_str

    title = "타카치호 보트 빈자리!"
    message = f"{label} 09:00 (남은자리: 3) - 알림 테스트"
    print("알림 전송 중...")
    notify_windows(title, message)
    ntfy_topic = config.get("ntfy_topic", "")
    if ntfy_topic:
        notify_ntfy(ntfy_topic, title, message)
        print(f"ntfy 전송 완료 → https://ntfy.sh/{ntfy_topic}")
    print("완료!")


HELP = """사용법:
  python check.py set 2026-05-08              날짜 설정 (아무 시간)
  python check.py set 2026-05-08 09:00        날짜 + 특정 시각
  python check.py set 2026-05-08 09:00 12:00  날짜 + 시간 범위
  python check.py status                      설정된 날짜 예약현황
  python check.py alarm                       알림 테스트"""

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "set":
        cmd_set(sys.argv[2:])
    elif cmd == "status":
        cmd_status()
    elif cmd == "alarm":
        cmd_alarm()
    else:
        print(HELP)
