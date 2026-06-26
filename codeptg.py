"""
codeptg.py — Tự động nhập gift code VNG Games — Play Together VNG (661)
Trang: https://giftcode.vnggames.com/vn/redeem/661

Cài đặt: pip install requests
Chạy:    python codeptg.py
"""

import sys
import uuid
import os
import time
from datetime import datetime

try:
    import requests
except ImportError:
    print("❌ Chưa cài requests. Hãy chạy: pip install requests")
    sys.exit(1)

# ─── Cấu hình ────────────────────────────────────────────────────────────────

BASE_URL   = "https://vgrapi-sea.vnggames.com"
PAGE_URL   = "https://giftcode.vnggames.com/vn/redeem/661"
GAME_CODE  = "661"

# Tự phát hiện môi trường: Android dùng /sdcard, máy tính dùng thư mục script
_ANDROID_PATH = "/sdcard/autocode"
_LOCAL_PATH   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "autocode")

def _detect_data_dir():
    # Thử ghi vào /sdcard để kiểm tra Android
    try:
        test = os.path.join("/sdcard", ".writetest")
        with open(test, "w") as f:
            f.write("test")
        os.remove(test)
        return _ANDROID_PATH
    except Exception:
        return _LOCAL_PATH

DATA_DIR     = _detect_data_dir()
IDS_FILE     = os.path.join(DATA_DIR, "ids.txt")
CODES_FILE   = os.path.join(DATA_DIR, "codes.txt")
EXPIRED_FILE = os.path.join(DATA_DIR, "hethan.txt")

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://giftcode.vnggames.com",
    "Referer": PAGE_URL,
    "X-Client-Region": "VN",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}

# Mã lỗi → hành động
# "expired"  : code hết hạn/không tồn tại → lưu hethan.txt, bỏ khỏi codes.txt
# "used"     : nhân vật này đã dùng → bỏ qua code này cho ID hiện tại
# "success"  : thành công
# "limit"    : hết lượt dùng toàn cầu → lưu hethan.txt, bỏ khỏi codes.txt
# "skip"     : lỗi khác → thử tiếp

CODE_ACTIONS = {
    1:    "success",
    2:    "expired",
    3:    "used",
    4:    "expired",
    5:    "limit",
    6:    "skip",
    7:    "skip",
    8:    "expired",
    100:  "skip",
    2106: "expired",
    2107: "used",
    2108: "expired",
    2109: "skip",
    2110: "limit",
    2121: "used",   # Nhân vật này đã nhận code rồi
    2122: "limit",  # Code đã hết lượt dùng toàn server
    2123: "expired", # Code không hợp lệ / hết hạn
}

CODE_LABELS = {
    1:    "✅ Thành công! Vật phẩm đã vào hộp thư.",
    2:    "❌ Code không hợp lệ.",
    3:    "⚠️  Nhân vật này đã dùng code rồi.",
    4:    "❌ Code đã hết hạn.",
    5:    "❌ Code đã đạt giới hạn lượt dùng.",
    6:    "⚠️  Nhân vật không đủ điều kiện.",
    7:    "⚠️  Server không hợp lệ.",
    8:    "❌ Code không áp dụng cho game này.",
    100:  "⚠️  Lỗi hệ thống.",
    2106: "❌ Code không tồn tại.",
    2107: "⚠️  Nhân vật này đã dùng code rồi.",
    2108: "❌ Code đã hết hạn.",
    2109: "⚠️  Nhân vật không đủ điều kiện.",
    2110: "❌ Code hết lượt dùng.",
    2121: "⚠️  Nhân vật này đã nhận code rồi.",
    2122: "❌ Code hết lượt dùng toàn server.",
    2123: "❌ Code không hợp lệ / hết hạn.",
}

# ─── Quản lý thư mục & file ──────────────────────────────────────────────────

def init_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        print(f"📁 Đã tạo thư mục: {DATA_DIR}")
    for f in [IDS_FILE, CODES_FILE, EXPIRED_FILE]:
        if not os.path.exists(f):
            open(f, "w", encoding="utf-8").close()
    print(f"📂 Thư mục dữ liệu: {DATA_DIR}")
    print(f"   ├── ids.txt     — danh sách ID nhân vật")
    print(f"   ├── codes.txt   — danh sách gift code")
    print(f"   └── hethan.txt  — code hết hạn / không hợp lệ")


def read_lines(filepath):
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def write_lines(filepath, lines):
    with open(filepath, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(line + "\n")


def append_line(filepath, text):
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(text + "\n")

# ─── API ─────────────────────────────────────────────────────────────────────

def make_headers():
    h = dict(HEADERS)
    h["x-request-id"] = str(uuid.uuid4())
    return h


def redeem_one(session, role_id, code):
    """Gọi API redeem, trả về (error_code, raw_json)."""
    payload = {
        "gameCode": GAME_CODE,
        "roleId":   role_id,
        "code":     code,
    }
    resp = session.post(
        f"{BASE_URL}/coordinator/api/v1/code/redeem",
        json=payload,
        headers=make_headers(),
        timeout=20,
    )
    raw = resp.json()
    ec  = raw.get("errorCode") or raw.get("code")
    return (int(ec) if ec is not None else None), raw

# ─── Thêm ID / Code ──────────────────────────────────────────────────────────

def add_ids():
    print()
    print("Nhập các ID nhân vật (mỗi dòng 1 ID, Enter trắng để kết thúc):")
    existing = set(read_lines(IDS_FILE))
    added = 0
    while True:
        line = input("  ID: ").strip()
        if not line:
            break
        if line in existing:
            print(f"  ⚠️  ID '{line}' đã có trong danh sách.")
        else:
            append_line(IDS_FILE, line)
            existing.add(line)
            added += 1
            print(f"  ✅ Đã lưu ID: {line}")
    print(f"  → Đã thêm {added} ID mới.")


def add_codes():
    print()
    print("Nhập các gift code (mỗi dòng 1 code, Enter trắng để kết thúc):")
    existing = set(read_lines(CODES_FILE))
    added = 0
    while True:
        line = input("  Code: ").strip().upper()
        if not line:
            break
        if line in existing:
            print(f"  ⚠️  Code '{line}' đã có trong danh sách.")
        else:
            append_line(CODES_FILE, line)
            existing.add(line)
            added += 1
            print(f"  ✅ Đã lưu code: {line}")
    print(f"  → Đã thêm {added} code mới.")

# ─── Chạy tất cả ─────────────────────────────────────────────────────────────

def run_all():
    ids   = read_lines(IDS_FILE)
    codes = read_lines(CODES_FILE)

    if not ids:
        print("⚠️  Chưa có ID nào trong ids.txt. Vui lòng thêm ID trước.")
        return
    if not codes:
        print("⚠️  Chưa có code nào trong codes.txt. Vui lòng thêm code trước.")
        return

    print()
    print(f"▶  Bắt đầu: {len(ids)} ID — {len(codes)} code")
    print("=" * 55)

    session      = requests.Session()
    # codes_set giữ các code còn hiệu lực (toàn cục)
    active_codes = list(codes)
    # Tập code hết hạn / hết lượt — sẽ xoá khỏi codes.txt sau
    to_remove    = set()
    ts           = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    total_success = 0
    total_expired = 0
    total_used    = 0

    for idx, role_id in enumerate(ids, 1):
        print()
        print(f"👤 [{idx}/{len(ids)}] ID: {role_id}")
        print("-" * 45)

        if not active_codes:
            print("   ℹ️  Không còn code nào để nhập.")
            break

        for code in list(active_codes):
            if code in to_remove:
                continue

            label = f"   🎁 {code}"
            try:
                ec, raw = redeem_one(session, role_id, code)
            except requests.exceptions.ConnectionError:
                print(f"{label} → ❌ Mất kết nối mạng!")
                time.sleep(3)
                continue
            except requests.exceptions.Timeout:
                print(f"{label} → ⏱️  Timeout, thử lại...")
                time.sleep(3)
                continue
            except Exception as e:
                print(f"{label} → ⚠️  Lỗi: {e}")
                continue

            action  = CODE_ACTIONS.get(ec, "skip")
            label_t = CODE_LABELS.get(ec, f"Mã lỗi: {ec}")

            print(f"{label} → {label_t}")

            if action == "success":
                total_success += 1
                # Code dùng được cho nhân vật này nhưng giữ lại cho ID khác
                # (VNG giới hạn 1 lần/nhân vật, không phải 1 lần tổng)

            elif action in ("expired", "limit"):
                total_expired += 1
                to_remove.add(code)
                append_line(
                    EXPIRED_FILE,
                    f"[{ts}] {code}  ({label_t.strip()})"
                )

            elif action == "used":
                total_used += 1
                # Chỉ bỏ qua cho ID này, ID khác vẫn thử

            # Nghỉ nhỏ giữa các request để không spam
            time.sleep(0.8)

        # Xoá code đã hết hạn/hết lượt khỏi danh sách active
        active_codes = [c for c in active_codes if c not in to_remove]

    # ── Cập nhật codes.txt: bỏ các code hết hạn ──────────────────────────────
    if to_remove:
        remaining = [c for c in codes if c not in to_remove]
        write_lines(CODES_FILE, remaining)
        print()
        print(f"🗑️  Đã xoá {len(to_remove)} code hết hạn/hết lượt khỏi codes.txt")
        print(f"   (Đã lưu vào hethan.txt để tham khảo)")

    # ── Tổng kết ──────────────────────────────────────────────────────────────
    print()
    print("=" * 55)
    print("📊 KẾT QUẢ:")
    print(f"   ✅ Thành công : {total_success} lượt")
    print(f"   ❌ Hết hạn   : {total_expired} code (đã lưu hethan.txt)")
    print(f"   ⚠️  Đã dùng   : {total_used} lượt (bỏ qua)")
    print("=" * 55)

# ─── Menu chính ──────────────────────────────────────────────────────────────

def show_status():
    ids   = read_lines(IDS_FILE)
    codes = read_lines(CODES_FILE)
    print(f"   📋 IDs: {len(ids)} — Codes: {len(codes)}")


def main():
    print("=" * 55)
    print("   AUTO GIFT CODE — Play Together VNG (661)")
    print("=" * 55)
    print()

    init_data_dir()
    print()
    show_status()
    print()

    while True:
        print("┌─ MENU ───────────────────────────────────────")
        print("│  1. Thêm ID nhân vật mới")
        print("│  2. Thêm gift code mới")
        print("│  3. Chạy tất cả (mỗi ID dùng tất cả code)")
        print("│  4. Xem danh sách hiện tại")
        print("│  0. Thoát")
        print("└──────────────────────────────────────────────")
        choice = input("   Chọn: ").strip()

        if choice == "1":
            add_ids()
            print()
            show_status()
            print()

        elif choice == "2":
            add_codes()
            print()
            show_status()
            print()

        elif choice == "3":
            run_all()
            print()
            show_status()
            print()

        elif choice == "4":
            ids   = read_lines(IDS_FILE)
            codes = read_lines(CODES_FILE)
            print()
            print("👤 IDs:")
            if ids:
                for i, x in enumerate(ids, 1):
                    print(f"   {i}. {x}")
            else:
                print("   (trống)")
            print()
            print("🎁 Codes:")
            if codes:
                for i, x in enumerate(codes, 1):
                    print(f"   {i}. {x}")
            else:
                print("   (trống)")
            print()

        elif choice == "0":
            print("👋 Tạm biệt!")
            break
        else:
            print("⚠️  Lựa chọn không hợp lệ.\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⚠️  Đã dừng bởi người dùng.")
