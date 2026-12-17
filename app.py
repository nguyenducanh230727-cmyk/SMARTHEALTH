"""Bếp Calo v2 – tra calo, nhật ký ăn uống, tính nhu cầu, thực đơn 1 ngày / 7 ngày.
Chạy:  pip install flask  &&  python app.py   →  http://127.0.0.1:5000
"""
import json
import math
import os
import random
import re
import unicodedata
import secrets
import sqlite3
from flask import Flask, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "users.db")
KEY = os.path.join(BASE, "secret.key")
if not os.path.exists(KEY):
    with open(KEY, "w") as f:
        f.write(secrets.token_hex(32))
with open(KEY) as f:
    app.secret_key = f.read()
app.config.update(SESSION_COOKIE_SAMESITE="Lax")


def query(sql, args=()):
    con = sqlite3.connect(DB)
    try:
        with con:
            return con.execute(sql, args).fetchone()
    finally:
        con.close()


query("CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, pw TEXT NOT NULL, data TEXT)")


def credentials():
    d = request.get_json(force=True)
    return str(d.get("name", "")).strip().lower(), str(d.get("password", ""))


@app.post("/api/register")
def register():
    name, pw = credentials()
    if not (3 <= len(name) <= 30 and len(pw) >= 6):
        return jsonify(error="Tên từ 3–30 ký tự, mật khẩu từ 6 ký tự."), 400
    try:
        query("INSERT INTO users(name, pw) VALUES(?, ?)", (name, generate_password_hash(pw)))
    except sqlite3.IntegrityError:
        return jsonify(error="Tên đăng nhập đã có người dùng."), 409
    session["user"] = name
    return jsonify(name=name, data=None)


@app.post("/api/login")
def login():
    name, pw = credentials()
    row = query("SELECT pw, data FROM users WHERE name=?", (name,))
    if not row or not check_password_hash(row[0], pw):
        return jsonify(error="Sai tên đăng nhập hoặc mật khẩu."), 401
    session["user"] = name
    return jsonify(name=name, data=row[1])


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/me")
def me():
    row = query("SELECT data FROM users WHERE name=?", (session.get("user"),))
    return jsonify(name=session.get("user") if row else None, data=row[0] if row else None)


@app.post("/api/save")
def save_data():
    data = request.get_json(force=True).get("data")
    if "user" not in session or not isinstance(data, str) or len(data) > 500_000:
        return jsonify(error="Không lưu được."), 400
    query("UPDATE users SET data=? WHERE name=?", (data, session["user"]))
    return jsonify(ok=True)

# (tên, khẩu phần, kcal, đạm, tinh bột, béo, nhóm)
def slugify(t):
    t = unicodedata.normalize("NFD", t.replace("đ", "d").replace("Đ", "D"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


_RAW = [
    ("Phở bò", "1 tô", 450, 22, 60, 13, "sang"), ("Bánh mì trứng", "1 ổ", 350, 13, 42, 14, "sang"),
    ("Xôi xéo", "1 phần", 400, 8, 70, 9, "sang"), ("Cháo thịt bằm", "1 tô", 280, 12, 42, 6, "sang"),
    ("Bún riêu", "1 tô", 420, 20, 55, 13, "sang"), ("Yến mạch sữa", "1 bát", 220, 9, 34, 5, "sang"),
    ("Trứng ốp la", "2 quả", 180, 12, 1, 14, "sang"), ("Bánh cuốn", "1 đĩa", 320, 12, 52, 7, "sang"),
    ("Hủ tiếu", "1 tô", 430, 20, 58, 12, "sang"), ("Bột chiên trứng", "1 đĩa", 480, 14, 55, 22, "sang"),
    ("Cơm trắng", "1 chén (150g)", 200, 4, 44, 0.4, "com"), ("Cơm gạo lứt", "1 chén (150g)", 170, 4, 36, 1.4, "com"),
    ("Thịt kho trứng", "1 phần", 300, 20, 6, 22, "man"), ("Cá kho", "1 khúc", 180, 22, 4, 8, "man"),
    ("Ức gà nướng", "100g", 165, 31, 0, 4, "man"), ("Bò xào rau", "1 đĩa", 250, 20, 10, 14, "man"),
    ("Đậu hũ sốt cà", "2 miếng", 160, 10, 8, 10, "man"), ("Tôm rim", "1 phần", 150, 20, 5, 5, "man"),
    ("Cá hồi áp chảo", "100g", 206, 22, 0, 13, "man"), ("Sườn xào chua ngọt", "1 phần", 330, 18, 14, 22, "man"),
    ("Rau muống xào tỏi", "1 đĩa", 90, 3, 6, 6, "rau"), ("Rau luộc", "1 đĩa", 45, 3, 8, 0.5, "rau"),
    ("Salad rau trộn", "1 đĩa", 80, 2, 8, 5, "rau"), ("Su su xào", "1 đĩa", 70, 2, 8, 4, "rau"),
    ("Canh rau cải", "1 bát", 40, 3, 5, 1, "canh"), ("Canh chua cá", "1 bát", 90, 10, 8, 2, "canh"),
    ("Canh bí đỏ", "1 bát", 70, 3, 12, 2, "canh"), ("Canh mồng tơi", "1 bát", 45, 3, 6, 1, "canh"),
    ("Bún chả", "1 phần", 600, 28, 65, 24, "mot_mon"), ("Bún thịt nướng", "1 tô", 550, 24, 70, 18, "mot_mon"),
    ("Cơm gà luộc", "1 đĩa", 550, 32, 70, 15, "mot_mon"), ("Gỏi cuốn", "2 cuốn", 140, 8, 20, 2, "mot_mon"),
    ("Mì Quảng", "1 tô", 520, 26, 68, 16, "mot_mon"), ("Cơm tấm sườn", "1 đĩa", 650, 28, 82, 22, "mot_mon"),
    ("Bún bò Huế", "1 tô", 510, 26, 62, 16, "mot_mon"),
    ("Chuối", "1 quả", 90, 1, 23, 0.3, "phu"), ("Táo", "1 quả", 95, 0.5, 25, 0.3, "phu"),
    ("Cam", "1 quả", 60, 1, 15, 0.2, "phu"), ("Đu đủ", "1 chén", 60, 1, 15, 0.3, "phu"),
    ("Sữa chua", "1 hũ", 100, 4, 17, 2, "phu"), ("Sữa tươi không đường", "1 hộp 180ml", 110, 6, 9, 6, "phu"),
    ("Hạnh nhân", "30g", 170, 6, 6, 15, "phu"), ("Khoai lang luộc", "1 củ nhỏ", 130, 2, 30, 0.2, "phu"),
]
FOODS = [dict(id=i, slug=slugify(r[0]), name=r[0], serving=r[1], kcal=r[2], protein=r[3], carb=r[4], fat=r[5], cat=r[6])
         for i, r in enumerate(_RAW)]
BY_CAT = {}
for f in FOODS:
    BY_CAT.setdefault(f["cat"], []).append(f)

MEALS = [
    ("Bữa sáng", 0.25, [["sang"], ["sang", "phu"], ["sang", "sang"]]),
    ("Bữa trưa", 0.35, [["com", "man", "rau"], ["com", "man", "canh"], ["mot_mon", "canh"],
                        ["mot_mon"], ["com", "man", "man", "rau"]]),
    ("Bữa phụ", 0.10, [["phu"], ["phu", "phu"]]),
    ("Bữa tối", 0.30, [["com", "man", "rau"], ["com", "man", "canh"], ["mot_mon", "rau"],
                       ["com", "man", "man", "canh"]]),
]
ACTIVITY = {"it": 1.2, "nhe": 1.375, "vua": 1.55, "nhieu": 1.725}


def build_meal(target, templates, used):
    best = None
    for _ in range(500):
        items = [random.choice(BY_CAT[c]) for c in random.choice(templates)]
        if len({i["id"] for i in items}) < len(items):
            continue
        if any(i["id"] in used and i["cat"] != "com" for i in items):
            continue
        portions = [random.choice([0.5, 0.75, 1, 1.25, 1.5, 2])] + [1] * (len(items) - 1)
        err = abs(sum(i["kcal"] * p for i, p in zip(items, portions)) - target)
        if best is None or err < best[0]:
            best = (err, items, portions)
    return best[1], best[2]


def gen_day(kcal, avoid=()):
    used, meals, total = set(avoid), [], 0
    for name, ratio, templates in MEALS:
        items, portions = build_meal(kcal * ratio, templates, used)
        used.update(i["id"] for i in items)
        rows = [dict(name=i["name"], unit=i["serving"], qty=p, kcal=round(i["kcal"] * p),
                     protein=round(i["protein"] * p), carb=round(i["carb"] * p),
                     fat=round(i["fat"] * p)) for i, p in zip(items, portions)]
        meals.append(dict(meal=name, items=rows, kcal=sum(r["kcal"] for r in rows)))
        total += meals[-1]["kcal"]
    return dict(meals=meals, total=total)


def parse_kcal():
    try:
        k = float(request.get_json(force=True)["kcal"])
    except (KeyError, ValueError, TypeError):
        return None, (jsonify(error="Vui lòng nhập mức calo mỗi ngày."), 400)
    if not 1000 <= k <= 5000:
        return None, (jsonify(error="Mức calo nên nằm trong khoảng 1000 – 5000."), 400)
    return k, None


@app.post("/api/needs")
def needs():
    d = request.get_json(force=True)
    try:
        w, h, a = float(d["weight"]), float(d["height"]), float(d["age"])
    except (KeyError, ValueError):
        return jsonify(error="Vui lòng nhập đủ cân nặng, chiều cao và tuổi."), 400
    if not (20 <= w <= 300 and 100 <= h <= 250 and 10 <= a <= 100):
        return jsonify(error="Giá trị nằm ngoài khoảng hợp lý."), 400
    bmr = 10 * w + 6.25 * h - 5 * a + (5 if d.get("sex") == "nam" else -161)
    tdee = bmr * ACTIVITY.get(d.get("activity"), 1.2)
    target = max(1200, tdee + {"giam": -500, "tang": 400}.get(d.get("goal"), 0))
    bmi = w / (h / 100) ** 2
    status = "Thiếu cân" if bmi < 18.5 else "Bình thường" if bmi < 23 else "Thừa cân" if bmi < 25 else "Béo phì"
    return jsonify(bmr=round(bmr), tdee=round(tdee), target=round(target), bmi=round(bmi, 1),
                   status=status, water=round(w * 0.033, 1),
                   protein=round(target * .2 / 4), carb=round(target * .5 / 4), fat=round(target * .3 / 9),
                   ideal=[round(18.5 * (h / 100) ** 2), round(22.9 * (h / 100) ** 2)])


WORKOUTS = [("Đi bộ nhanh (5–6 km/h)", 4.3, "🚶"), ("Chạy bộ (8 km/h)", 8.3, "🏃"),
            ("Đạp xe (16–19 km/h)", 6.8, "🚴"), ("Bơi lội", 6.0, "🏊"), ("Nhảy dây", 11.0, "🪢"),
            ("Aerobic", 6.5, "💃"), ("Cầu lông", 5.5, "🏸"), ("Nâng tạ", 3.5, "🏋️"),
            ("HIIT", 8.0, "🔥"), ("Leo cầu thang", 8.8, "🪜"), ("Yoga", 2.5, "🧘")]

@app.post("/api/workout")
def workout():
    d = request.get_json(force=True)
    try:
        kcal, w, days = float(d["kcal"]), float(d["weight"]), int(d.get("days", 1))
    except (KeyError, ValueError, TypeError):
        return jsonify(error="Vui lòng nhập calo cần đốt và cân nặng."), 400
    if not (10 <= kcal <= 5000 and 20 <= w <= 300 and 1 <= days <= 7):
        return jsonify(error="Giá trị nằm ngoài khoảng hợp lý."), 400
    items = []
    for name, met, icon in WORKOUTS:
        minutes = kcal / (met * 3.5 * w / 200)
        items.append(dict(name=name, icon=icon, minutes=math.ceil(minutes), per_day=math.ceil(minutes / days)))
    warn = "Mức đốt mỗi ngày khá cao, hãy chia thành nhiều ngày hơn." if kcal / days > 1000 else ""
    return jsonify(items=items, kcal=round(kcal), per_day_kcal=round(kcal / days),
                   fat_g=round(kcal / 7.7), warn=warn)


@app.get("/api/foods")
def foods():
    return jsonify(FOODS)


@app.post("/api/menu")
def menu():
    k, err = parse_kcal()
    if err:
        return err
    return jsonify(days=[gen_day(k)], target=round(k))


@app.post("/api/week")
def week():
    k, err = parse_kcal()
    if err:
        return err
    return jsonify(days=[gen_day(k) for _ in range(7)], target=round(k))


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Bếp Calo</title>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&family=Be+Vietnam+Pro:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
:root{--bg:#f4f9fd;--card:#fff;--ink:#0b2a45;--mute:#526d85;--line:#dbe9f4;--g:#0369a1;--g2:#e3f2fc;--y:#67d0ee;--w:#e9a23b;--r:#d9482b;--b:#1d8fd6;--n:#1e3a8a;--leaf:#075985;--sh:0 1px 2px rgba(7,89,133,.06),0 12px 32px -18px rgba(7,89,133,.26);--hd:"Bricolage Grotesque","Be Vietnam Pro",sans-serif}
[data-t=dark]{--bg:#07131f;--card:#0d2033;--ink:#e6f2fc;--mute:#8fa9c0;--line:#1c3750;--g:#1585c5;--g2:#12304a;--n:#8fb3ff;--leaf:#0a3151;--sh:none;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15.5px/1.55 "Be Vietnam Pro",system-ui,sans-serif}
.wrap{max-width:1000px;margin:0 auto}
h1,h2,.brand,.big,.ring b{font-family:var(--hd)}
.hero{margin:16px 20px 0;padding:22px 28px;border-radius:28px;color:#fff;background:radial-gradient(circle at 88% 40%,#0ea5e9 0,transparent 45%),var(--leaf)}
.top{display:flex;justify-content:space-between;align-items:center}.brand{font-weight:800;font-size:1.2rem;color:var(--y)}
.ico{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.22);color:#fff;border-radius:99px;padding:6px 14px;font:inherit;font-size:.82rem;cursor:pointer}
.herobody{display:flex;align-items:center;justify-content:space-between;gap:20px}
h1{margin:14px 0 0;font-size:clamp(1.7rem,3.6vw,2.6rem);line-height:1.15;letter-spacing:-.02em}
.sub{max-width:440px;margin:8px 0 14px;opacity:.78}
.pill{display:inline-block;background:rgba(255,255,255,.12);border-radius:99px;padding:5px 14px;margin:0 6px 4px 0;font-weight:700;font-size:.85rem}
.heroimg{width:min(200px,28vw);flex:none;filter:drop-shadow(0 16px 20px rgba(0,0,0,.35))}
nav{display:flex;gap:4px;position:fixed;z-index:9;left:0;right:0;bottom:0;overflow-x:auto;background:var(--card);border-top:1px solid var(--line);padding:6px 6px calc(6px + env(safe-area-inset-bottom,0px))}
nav button{flex:1 0 76px;display:flex;flex-direction:column;align-items:center;gap:2px;border:0;background:none;color:var(--mute);font:inherit;font-size:.72rem;font-weight:500;padding:6px 4px;border-radius:12px;cursor:pointer;white-space:nowrap}
nav button i{font-style:normal;font-size:1.25rem}nav button:hover{background:var(--g2)}
nav button.on{background:var(--g2);color:var(--g);font-weight:700}
main{padding:18px 20px 110px}section{display:none}section.on{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:22px;margin-bottom:16px;box-shadow:var(--sh)}
h2{margin:0 0 14px;font-size:1.25rem;letter-spacing:-.01em}h3{margin:18px 0 8px;font-size:1rem}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0 12px}
label{display:block;font-size:.83rem;font-weight:500;color:var(--mute);margin-bottom:12px}
input,select{width:100%;margin-top:5px;padding:11px 13px;font:inherit;color:var(--ink);background:var(--bg);border:1px solid transparent;border-radius:12px}
input:focus,select:focus{border-color:var(--g);background:var(--card)}
:focus-visible{outline:3px solid var(--y);outline-offset:2px}
.btn{background:var(--g);color:#fff;border:1px solid transparent;padding:10px 20px;border-radius:99px;font:inherit;font-weight:700;cursor:pointer;margin:3px 6px 3px 0;transition:filter .15s,transform .1s}
.btn:hover{filter:brightness(1.08)}.btn:active{transform:scale(.97)}
.btn.y{background:var(--y);color:#06314a}.btn.o{background:transparent;color:var(--ink);border-color:var(--line)}.btn.s{padding:4px 13px;font-size:.83rem}
table{width:100%;border-collapse:collapse;font-size:.92rem}th,td{text-align:left;padding:10px 6px;border-bottom:1px solid var(--line)}
th{color:var(--mute);font-weight:500}.n{text-align:right;font-variant-numeric:tabular-nums}.mute{color:var(--mute);font-size:.87rem}
.ring{--p:0;--c:var(--g);width:196px;aspect-ratio:1;border-radius:50%;background:conic-gradient(var(--c) calc(var(--p)*1%),var(--g2) 0);display:grid;place-items:center;margin:6px auto}
.ring>div{width:82%;aspect-ratio:1;border-radius:50%;background:var(--card);display:grid;place-items:center;text-align:center;line-height:1.2}
.ring b{font-size:2.6rem;font-weight:800;letter-spacing:-.03em}
.mac{margin:14px 0}.mac .bar,.bar2{height:10px;border-radius:99px;background:var(--g2);overflow:hidden}.mac i,.bar2 i{display:block;height:100%;border-radius:99px;transition:width .4s}
.bar2 i{background:linear-gradient(90deg,var(--g),var(--y))}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 16px}
.chip{border:1px solid var(--line);background:transparent;color:var(--ink);padding:6px 14px;border-radius:99px;font:inherit;font-size:.84rem;cursor:pointer}
.chip.on{background:var(--ink);border-color:var(--ink);color:var(--card)}
.cup{width:32px;height:42px;border:2px solid var(--b);border-radius:5px 5px 13px 13px;background:transparent;cursor:pointer;margin:3px}.cup.f{background:linear-gradient(#8fd3f7,var(--b))}
.list{max-height:340px;overflow:auto}.err{color:var(--r);margin:6px 0}
.big{font-size:2.4rem;font-weight:800;color:var(--g);line-height:1.1}.stats{display:flex;flex-wrap:wrap;gap:28px;margin:10px 0}.stats span{display:block;font-size:.8rem;color:var(--mute)}
.tag{display:inline-block;background:var(--g2);color:var(--g);border-radius:99px;padding:2px 12px;font-size:.83rem;font-weight:700}
.tip{background:var(--g2);border-radius:16px;padding:13px 18px;margin-bottom:16px}
.fg{display:grid;grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:14px}
.fc{border:1px solid var(--line);border-radius:18px;overflow:hidden;transition:transform .2s,box-shadow .2s}.fc:hover{transform:translateY(-3px);box-shadow:var(--sh)}
.tile{position:relative;overflow:hidden;display:grid;place-items:center;height:118px;font-size:3.5rem}.tile img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.fb{padding:11px 13px 13px;display:flex;flex-direction:column;gap:3px}.fb b{line-height:1.25}
.fm{display:flex;justify-content:space-between;align-items:center;gap:6px;margin:5px 0 7px;flex-wrap:wrap}
.kc{background:#d6ecfb;color:#075985;font-weight:700;font-size:.78rem;border-radius:99px;padding:2px 10px}
.t-sang,.t-man,.t-mot_mon,.t-mine{background:#d3eafb}.t-com,.t-rau,.t-canh,.t-phu{background:#e4f4fd}
.bars{display:flex;align-items:flex-end;gap:8px;height:130px;position:relative;border-bottom:1px solid var(--line)}
.bc{flex:1;height:100%;display:flex;align-items:flex-end}.bc i{width:100%;border-radius:8px 8px 0 0;min-height:3px;transition:height .5s}
.bl{display:flex;gap:8px;margin-top:4px}.bl small{flex:1;text-align:center;color:var(--mute);font-size:.72rem}
.gl{position:absolute;left:0;right:0;border-top:2px dashed var(--y);z-index:1}
.bg{display:grid;grid-template-columns:repeat(auto-fill,minmax(105px,1fr));gap:10px}
.bd{text-align:center;padding:14px 6px;border-radius:18px;background:var(--bg);filter:grayscale(1);opacity:.5}.bd.on{filter:none;opacity:1;background:var(--g2)}.bd span{font-size:2.2rem;display:block}.bd small{font-size:.75rem}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0}.opts .btn{margin:0;font-size:1.1rem}.opts .ok{background:var(--g);color:#fff}.opts .bad{background:var(--r);color:#fff}
.spin{text-align:center;min-height:170px;padding-top:12px}.spinem{font-size:4.5rem}
.toast{position:fixed;bottom:90px;left:50%;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:11px 20px;border-radius:99px;opacity:0;pointer-events:none;transition:opacity .25s;z-index:10}.toast.on{opacity:1}
.gd{display:flex;gap:4px;flex-wrap:wrap;margin-top:8px}.gd .btn{text-decoration:none}
dialog{width:min(440px,92vw);max-height:90vh;border:1px solid var(--line);border-radius:22px;padding:20px;background:var(--card);color:var(--ink)}dialog::backdrop{background:rgba(4,30,55,.6)}
#sim{width:100%;background:var(--g2);border-radius:16px;fill:none;stroke:var(--g);stroke-width:7;stroke-linecap:round;stroke-linejoin:round}
@media(min-width:1000px){body{padding-left:220px}
nav{flex-direction:column;top:0;right:auto;width:220px;padding:24px 14px;border-top:0;border-right:1px solid var(--line)}
nav button{flex:0 0 auto;flex-direction:row;gap:12px;font-size:.95rem;padding:11px 14px}
.toast{bottom:24px}}
@media(max-width:600px){.heroimg{display:none}.hero{margin:10px 12px 0;padding:18px}main{padding:14px 12px 110px}.card{padding:17px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
@media print{.hero,nav,.noprint{display:none}body{background:#fff;padding:0}.card{box-shadow:none}}
</style></head><body>
<div class="hero">
<div class="wrap"><div class="top"><div class="brand">Bếp Calo</div>
<button class="ico" id="theme" aria-label="Đổi giao diện sáng tối">Sáng / tối</button></div>
<div class="herobody"><div><h1>Ăn ngon, ăn đủ, sống khỏe.</h1>
<p class="sub">Tra calo món Việt, ghi nhật ký ăn uống và lên thực đơn theo mục tiêu của bạn.</p>
<div id="heroChips"></div></div>
<svg class="heroimg" viewBox="0 0 240 175" aria-hidden="true"><g fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".75"><path d="M90 44c-10-10 10-18 0-30M120 44c-10-10 10-18 0-30M150 44c-10-10 10-18 0-30"/></g>
<path d="M118 70l92-52M130 76l92-52" stroke="#bae6fd" stroke-width="5" stroke-linecap="round"/>
<path d="M24 82h192c0 54-40 86-96 86S24 136 24 82z" fill="#fff"/><path d="M32 106h176c-6 10-12 18-20 24H52c-8-6-14-14-20-24z" fill="#0284c7" opacity=".85"/>
<ellipse cx="120" cy="82" rx="96" ry="22" fill="#7dd3fc"/><path d="M52 82q22-14 44 0t44 0t44 0" stroke="#f0f9ff" stroke-width="5" fill="none" stroke-linecap="round"/>
<circle cx="78" cy="76" r="8" fill="#0369a1"/><circle cx="164" cy="78" r="7" fill="#0369a1"/><circle cx="120" cy="74" r="12" fill="#fff"/><circle cx="120" cy="74" r="5.5" fill="#38bdf8"/></svg></div></div></div>
<nav><button class="on" data-t="today"><i aria-hidden="true">🏠</i>Hôm nay</button><button data-t="foods"><i aria-hidden="true">🔎</i>Tra món</button><button data-t="menu"><i aria-hidden="true">📋</i>Thực đơn</button><button data-t="work"><i aria-hidden="true">💪</i>Tập luyện</button><button data-t="fun"><i aria-hidden="true">🎲</i>Vui</button><button data-t="acc"><i aria-hidden="true">👤</i>Tài khoản</button></nav>
<main><div class="wrap">

<section id="today" class="on"><div class="tip" id="tip"></div><div class="row">
<div class="card"><h2>Năng lượng hôm nay</h2><div class="ring" id="ring"><div><div><b id="eaten">0</b><br><span class="mute">/ <span id="goalTxt"></span> kcal</span></div></div></div>
<p class="mute" id="left" style="text-align:center"></p>
<label style="max-width:220px;margin:auto">Mục tiêu mỗi ngày (kcal)<input id="goal" type="number"></label></div>
<div class="card"><h2>Dinh dưỡng</h2><div id="macros"></div>
<h3>Nước uống <span class="mute" id="waterTxt"></span></h3><div id="cups"></div></div></div>
<div class="card"><h2>Nhật ký</h2><div id="log"></div><button class="btn o s" id="clear">Xóa nhật ký hôm nay</button></div></section>

<section id="foods"><div class="card"><h2>Tìm món ăn</h2>
<div class="grid"><label>Thêm vào<select id="mealSel"><option>Bữa sáng</option><option>Bữa trưa</option><option>Bữa tối</option><option>Bữa phụ</option></select></label>
<label>Tìm kiếm<input id="q" type="search" placeholder="phở, cơm, chuối..."></label></div>
<div class="chips" id="chips"></div><div id="ft" class="fg"></div></div>
<div class="card"><h2>Thêm món của riêng bạn</h2><div class="grid">
<label>Tên món<input id="cn"></label><label>Khẩu phần<input id="cs" value="1 phần"></label>
<label>kcal<input id="ck" type="number"></label><label>Đạm (g)<input id="cp" type="number" value="0"></label>
<label>Tinh bột (g)<input id="cc" type="number" value="0"></label><label>Béo (g)<input id="cf" type="number" value="0"></label></div>
<button class="btn" id="addC">Lưu món</button><span class="err" id="cErr"></span></div></section>



<section id="menu"><div class="card noprint"><h2>Lên thực đơn</h2>
<div class="grid"><label>Calo mỗi ngày<input id="kcal" type="number"></label>
<label>Kiểu thực đơn<select id="span"><option value="1">1 ngày</option><option value="7">7 ngày</option></select></label></div>
<button class="btn" id="gen">Tạo thực đơn</button><button class="btn y" id="shop">Danh sách đi chợ</button>
<button class="btn o" id="dl">Tải .txt</button><button class="btn o" onclick="print()">In</button><div class="err" id="mErr"></div></div>
<div id="mOut"></div>
<div class="card" id="sick"><h2>Thực đơn cho người bệnh</h2><p class="mute">Chọn một hoặc nhiều bệnh đang mắc.</p><div class="chips" id="ills"></div>
<label style="max-width:220px">Kiểu thực đơn<select id="iSpan"><option value="1">1 ngày</option><option value="7">7 ngày</option></select></label>
<button class="btn" id="iGen">Tạo thực đơn theo bệnh</button><div class="err" id="iErr"></div><div id="iOut"></div></div>
</section>

<section id="work"><div class="card"><h2>Tập luyện để đốt calo</h2>
<div class="grid"><label>Calo cần đốt (kcal)<input id="wk" type="number"></label>
<label>Cân nặng (kg)<input id="ww" type="number"></label>
<label>Chia trong<select id="wd"><option value="1">1 ngày</option><option value="3">3 ngày</option><option value="5">5 ngày</option><option value="7">7 ngày</option></select></label></div>
<button class="btn" id="wgo">Gợi ý bài tập</button><button class="btn o" id="wfill">Lấy lượng calo đang vượt hôm nay</button>
<div class="err" id="wErr"></div></div><div id="wOut"></div></section>
<section id="acc"><div class="card"><h2>Tài khoản</h2><div id="authOut"><div class="grid"><label>Tên đăng nhập<input id="au" autocomplete="username"></label><label>Mật khẩu (từ 6 ký tự)<input id="ap" type="password" autocomplete="current-password"></label></div>
<button class="btn" id="login">Đăng nhập</button><button class="btn o" id="reg">Tạo tài khoản</button><div class="err" id="aErr"></div><p class="mute">Đăng nhập để lưu nhật ký, nhu cầu và tiến độ theo từng người.</p></div>
<div id="authIn" hidden><p>Xin chào <b id="aname"></b>. Dữ liệu của bạn được tự động lưu.</p><button class="btn o" id="logout">Đăng xuất</button></div></div><div class="card"><h2>Thông tin cơ thể</h2><div class="grid">
<label>Giới tính<select id="sex"><option value="nam">Nam</option><option value="nu">Nữ</option></select></label>
<label>Tuổi<input id="age" type="number" value="30"></label><label>Chiều cao (cm)<input id="height" type="number" value="165"></label>
<label>Cân nặng (kg)<input id="weight" type="number" value="60"></label>
<label>Vận động<select id="activity"><option value="it">Ít</option><option value="nhe">Nhẹ (1–3 buổi/tuần)</option><option value="vua">Vừa (3–5 buổi)</option><option value="nhieu">Nhiều (6–7 buổi)</option></select></label>
<label>Mục tiêu<select id="gl"><option value="giu">Giữ cân</option><option value="giam">Giảm cân</option><option value="tang">Tăng cân</option></select></label></div>
<button class="btn" id="calc">Tính nhu cầu</button><div class="err" id="nErr"></div></div><div id="nOut"></div><div class="row"><div class="card"><h2>Cấp độ của bạn</h2><div id="lvl"></div></div>
<div class="card"><h2>Calo 7 ngày qua</h2><div id="bars"></div></div></div>
<div class="card"><h2>Huy hiệu</h2><div class="bg" id="badges"></div></div>
<div class="card"><h2>Cân nặng</h2><div class="grid" style="max-width:420px"><label>Cân nặng hôm nay (kg)<input id="wi" type="number" step="0.1"></label></div>
<button class="btn" id="wsave">Lưu cân nặng</button><div id="wchart"></div></div></section>
<dialog id="dlg" aria-labelledby="dname"><h2 id="dname"></h2><iframe id="vid" title="Video hướng dẫn" allow="autoplay; encrypted-media; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin" style="width:100%;aspect-ratio:16/9;border:0;border-radius:16px" hidden></iframe><svg id="sim" viewBox="0 0 200 180" role="img" aria-label="Hình mô phỏng động tác"></svg>
<ol id="dsteps"></ol><button class="btn" id="dplay">Tạm dừng</button><a class="btn o" id="dyt" target="_blank" rel="noopener" style="text-decoration:none">Xem trên YouTube</a><button class="btn o" id="dx">Đóng</button></dialog>


<section id="fun"><div class="row"><div class="card"><h2>🎲 Hôm nay ăn gì?</h2>
<p class="mute">Bí món? Quay để chọn một món phù hợp với lượng calo còn lại hôm nay.</p>
<label>Thêm vào<select id="spMeal"><option>Bữa sáng</option><option>Bữa trưa</option><option>Bữa tối</option><option>Bữa phụ</option></select></label>
<button class="btn y" onclick="spin()">Quay món</button><div id="spinOut" class="spin"></div></div>
<div class="card"><h2>🧠 Đoán calo</h2><p class="mute" id="qscore"></p><div id="qBox"></div><p class="mute">Các đáp án được làm tròn đến 10 kcal.</p></div></div></section>
</div></main><div class="toast" id="toast"></div>
<script>
const $=s=>document.querySelector(s),loc=d=>new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,10),today=()=>loc(new Date()),
dayKey=o=>{const d=new Date();d.setDate(d.getDate()-o);return loc(d)};
const CAT={sang:"Bữa sáng",com:"Cơm",man:"Món mặn",rau:"Rau",canh:"Canh",mot_mon:"Món một tô",phu:"Ăn vặt, trái cây",mine:"Của tôi"};
const MEALS=["Bữa sáng","Bữa trưa","Bữa tối","Bữa phụ"];
let S={},FOODS=[],cat="all",MENU=null;
try{S=JSON.parse(localStorage.getItem("calo"))||{}}catch(e){}
if(S.day!==today()){S.day=today();S.log=[];S.water=0;S.burned=0}
S.burned=S.burned||0;S.hist=S.hist||{};S.weights=S.weights||[];S.bd=S.bd||[];S.goal=S.goal||1800;S.custom=S.custom||[];S.log=S.log||[];S.water=S.water||0;S.dark=S.dark||false;
let synced=false,timer;
const push=()=>fetch("/api/save",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({data:JSON.stringify(S)})});
const save=()=>{try{localStorage.setItem("calo",JSON.stringify(S))}catch(e){}if(synced){clearTimeout(timer);timer=setTimeout(push,300)}};
const toast=t=>{const e=$("#toast");e.textContent=t;e.classList.add("on");setTimeout(()=>e.classList.remove("on"),1600)};
const post=async(u,d)=>{const r=await fetch(u,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});
  let j;try{j=await r.json()}catch(e){j={error:`Máy chủ trả về lỗi ${r.status}. Hãy xem cửa sổ terminal đang chạy app.py.`}}return[r.ok,j]};
const applyTheme=()=>document.documentElement.dataset.t=S.dark?"dark":"light";applyTheme();
$("#theme").onclick=()=>{S.dark=!S.dark;applyTheme();save()};
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{document.querySelectorAll("nav button,section").forEach(e=>e.classList.remove("on"));b.classList.add("on");$("#"+b.dataset.t).classList.add("on")});

function renderToday(){
  const t={kcal:0,protein:0,carb:0,fat:0};S.log.forEach(e=>{for(const k in t)t[k]+=e[k]*e.n});
  S.hist[S.day]={kcal:Math.round(t.kcal),goal:S.goal,water:S.water,burned:S.burned};const p=Math.max(0,t.kcal-S.burned)/S.goal*100;$("#goal").value=S.goal;$("#goalTxt").textContent=S.goal;$("#eaten").textContent=Math.round(t.kcal);
  const r=$("#ring");r.style.setProperty("--p",Math.min(100,p));r.style.setProperty("--c",p>110?"var(--r)":p>90?"var(--w)":"var(--g)");
  const d=Math.round(S.goal-t.kcal+S.burned);$("#left").textContent=(d>=0?`Còn ${d} kcal`:`Vượt ${-d} kcal`)+(S.burned?` (đã đốt ${S.burned} kcal)`:"");
  const M=[["Đạm",t.protein,S.goal*.2/4,"var(--b)"],["Tinh bột",t.carb,S.goal*.5/4,"var(--y)"],["Chất béo",t.fat,S.goal*.3/9,"var(--n)"]];
  $("#macros").innerHTML=M.map(m=>`<div class="mac"><div style="display:flex;justify-content:space-between"><span>${m[0]}</span><span class="mute">${Math.round(m[1])} / ${Math.round(m[2])} g</span></div><div class="bar"><i style="width:${Math.min(100,m[1]/m[2]*100)}%;background:${m[3]}"></i></div></div>`).join("");
  $("#cups").innerHTML=[...Array(8)].map((_,i)=>`<button class="cup ${i<S.water?"f":""}" aria-label="Ly nước ${i+1}" onclick="setWater(${i+1})"></button>`).join("");
  $("#waterTxt").textContent=`${S.water}/8 ly`;
  $("#log").innerHTML=S.log.length?MEALS.map(m=>{const L=S.log.filter(e=>e.meal===m);if(!L.length)return"";
    return`<h3>${m} <span class="tag">${Math.round(L.reduce((a,e)=>a+e.kcal*e.n,0))} kcal</span></h3><table>`+L.map(e=>{const i=S.log.indexOf(e);
    return`<tr><td>${em(e.name)} ${esc(e.name)}<br><span class="mute">${esc(e.serving)}</span></td><td class="n"><button class="btn o s" onclick="chg(${i},-1)">−</button> ${e.n} <button class="btn o s" onclick="chg(${i},1)">+</button></td><td class="n">${Math.round(e.kcal*e.n)}</td></tr>`}).join("")+"</table>"}).join(""):'<p class="mute">Chưa có món nào. Vào tab “Tra món” để thêm.</p>';
  renderProgress();save()}
const setWater=n=>{S.water=S.water===n?n-1:n;renderToday()};
const chg=(i,d)=>{S.log[i].n+=d;if(S.log[i].n<=0)S.log.splice(i,1);renderToday()};
$("#goal").onchange=e=>{S.goal=Math.max(800,+e.target.value||1800);$("#kcal").value=S.goal;renderToday()};
$("#clear").onclick=()=>{S.log=[];S.water=0;renderToday()};

const all=()=>FOODS.concat(S.custom);
function renderChips(){$("#chips").innerHTML=["all",...Object.keys(CAT)].map(c=>`<button class="chip ${cat===c?"on":""}" onclick="cat='${c}';renderChips();renderFoods()">${c==="all"?"Tất cả":CAT[c]}</button>`).join("")}
function addFood(i){const f=all()[i],m=$("#mealSel").value,e=S.log.find(x=>x.name===f.name&&x.meal===m);
  e?e.n++:S.log.push({name:f.name,serving:f.serving,kcal:f.kcal,protein:f.protein,carb:f.carb,fat:f.fat,meal:m,n:1});
  renderToday();toast(`Đã thêm ${f.name} vào ${m}`)}
$("#q").oninput=renderFoods;
$("#addC").onclick=()=>{const g=id=>$("#"+id).value,k=+g("ck");
  if(!g("cn").trim()||!(k>0)){$("#cErr").textContent="Nhập tên món và số kcal lớn hơn 0.";return}
  $("#cErr").textContent="";S.custom.push({name:g("cn").trim(),serving:g("cs")||"1 phần",kcal:k,protein:+g("cp")||0,carb:+g("cc")||0,fat:+g("cf")||0,cat:"mine"});
  $("#cn").value="";$("#ck").value="";save();renderFoods();toast("Đã lưu món của bạn")};

$("#calc").onclick=async()=>{const g=id=>$("#"+id).value;
  const[ok,d]=await post("/api/needs",{sex:g("sex"),age:g("age"),height:g("height"),weight:g("weight"),activity:g("activity"),goal:g("gl")});
  $("#nErr").textContent=ok?"":d.error;if(!ok){$("#nOut").innerHTML="";return}
  $("#nOut").innerHTML=`<div class="row"><div class="card"><div class="stats"><div><span>BMI</span><b class="big">${d.bmi}</b></div><div><span>Đánh giá</span><b>${d.status}</b></div></div>
  <p class="mute">Cân nặng hợp lý với chiều cao của bạn: ${d.ideal[0]}–${d.ideal[1]} kg.</p>
  <div class="stats"><div><span>BMR</span><b>${d.bmr} kcal</b></div><div><span>TDEE</span><b>${d.tdee} kcal</b></div><div><span>Nước nên uống</span><b>${d.water} lít</b></div></div></div>
  <div class="card"><span class="mute">Nên ăn mỗi ngày</span><div class="big">${d.target} kcal</div>
  <p class="mute">Gợi ý: đạm ${d.protein}g · tinh bột ${d.carb}g · béo ${d.fat}g</p>
  <button class="btn" onclick="useGoal(${d.target})">Đặt làm mục tiêu hằng ngày</button></div></div>`};
function useGoal(k){S.goal=k;$("#kcal").value=k;renderToday();toast("Đã đặt mục tiêu "+k+" kcal")}

async function genMenu(){const[ok,d]=await post($("#span").value==="7"?"/api/week":"/api/menu",{kcal:$("#kcal").value});
  $("#mErr").textContent=ok?"":d.error;if(!ok)return;MENU=d;
  $("#mOut").innerHTML=d.days.map((day,i)=>`<div class="card"><h2>${d.days.length>1?"Ngày "+(i+1):"Thực đơn hôm nay"} <span class="tag">${day.total} kcal</span></h2>`+
  day.meals.map(m=>`<h3>${m.meal} · ${m.kcal} kcal</h3><table>`+m.items.map(r=>`<tr><td>${em(r.name)} ${r.name}<br><span class="mute">${r.qty} × ${r.unit}</span></td><td class="n mute">${r.protein}/${r.carb}/${r.fat} g</td><td class="n">${r.kcal}</td></tr>`).join("")+"</table>").join("")+"</div>").join("")}
$("#gen").onclick=genMenu;
const shopList=()=>{const m={};MENU.days.forEach(d=>d.meals.forEach(x=>x.items.forEach(r=>{const k=r.name+"|"+r.unit;m[k]=(m[k]||0)+r.qty})));
  return Object.entries(m).map(([k,v])=>{const[n,u]=k.split("|");return`${n}: ${+v.toFixed(2)} × ${u}`})};
$("#shop").onclick=()=>{if(!MENU){$("#mErr").textContent="Hãy tạo thực đơn trước.";return}
  $("#mOut").insertAdjacentHTML("afterbegin",`<div class="card"><h2>Danh sách đi chợ</h2><ul>${shopList().map(x=>`<li>${x}</li>`).join("")}</ul></div>`)};
$("#dl").onclick=()=>{if(!MENU){$("#mErr").textContent="Hãy tạo thực đơn trước.";return}
  const t=MENU.days.map((d,i)=>`NGÀY ${i+1} (${d.total} kcal)\n`+d.meals.map(m=>`- ${m.meal} (${m.kcal} kcal)\n`+m.items.map(r=>`    ${r.name}: ${r.qty} × ${r.unit}`).join("\n")).join("\n")).join("\n\n")+"\n\nDANH SÁCH ĐI CHỢ\n"+shopList().join("\n");
  const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([t],{type:"text/plain;charset=utf-8"}));a.download="thuc-don.txt";a.click()};

const EM=[["bánh mì","🥖"],["canh","🍲"],["phở","🍜"],["bún","🍜"],["hủ tiếu","🍜"],["mì","🍜"],["cơm","🍚"],["xôi","🍙"],["cháo","🥣"],["gỏi","🥗"],["trứng","🍳"],["gà","🍗"],["cá","🐟"],["tôm","🍤"],["bò","🥩"],["thịt","🥩"],["sườn","🍖"],["đậu","🥡"],["salad","🥗"],["su su","🥒"],["rau","🥬"],["chuối","🍌"],["táo","🍎"],["cam","🍊"],["đu đủ","🍈"],["yến mạch","🥣"],["sữa","🥛"],["hạnh nhân","🌰"],["khoai","🍠"],["bánh","🥟"]];
const em=n=>{n=n.toLowerCase();return(EM.find(e=>n.includes(e[0]))||[0,"🍽️"])[1]};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));


$("#ww").value=S.w||60;$("#wk").value=300;
$("#wfill").onclick=()=>{const e=Math.round(S.log.reduce((a,x)=>a+x.kcal*x.n,0)-S.goal-S.burned);
  if(e>0)$("#wk").value=e;else toast("Hôm nay bạn chưa vượt mục tiêu calo")};
$("#wgo").onclick=async()=>{S.w=+$("#ww").value;save();
  const[ok,d]=await post("/api/workout",{kcal:$("#wk").value,weight:$("#ww").value,days:$("#wd").value});
  $("#wErr").textContent=ok?"":d.error;if(!ok){$("#wOut").innerHTML="";return}
  $("#wOut").innerHTML=`<div class="card"><p>Đốt <b>${d.kcal} kcal</b> tương đương khoảng ${d.fat_g} g mỡ. ${d.warn}</p>
  <div class="fg">`+
  d.items.map((x,i)=>`<div class="fc"><div class="tile t-sang" style="height:80px">${x.icon}</div><div class="fb"><b>${x.name}</b><span class="kc" style="align-self:flex-start">${x.minutes} phút</span><span class="mute">${x.per_day} phút mỗi ngày</span><div class="gd"><button class="btn o s" onclick="showSim(${i},1)">▶ Video</button><button class="btn s" onclick="showSim(${i})">Mô phỏng</button></div></div></div>`).join("")+
  `</div><p class="mute">Ước tính theo chỉ số MET, thực tế phụ thuộc cường độ. Hãy khởi động kỹ và nghỉ ngay nếu thấy đau hoặc chóng mặt.</p>
  <button class="btn" onclick="burn(${d.per_day_kcal})">Ghi nhận buổi tập hôm nay (${d.per_day_kcal} kcal)</button></div>`};
// Mỗi tư thế: đầu, cổ, hông, khuỷu+tay trái, khuỷu+tay phải, gối+chân trái, gối+chân phải (x,y)
const VID="1_xyH0qxDMM AyhGwp5ZJJI u54JRBerjk4 -clwylVeA5Y nMHfZ-yrFjA mE2dSFeTeDQ _cQpUs8ut0s pI1wH7pysNs G5rzhXODf-k NUAlhgiS1rA LAJLYVPyjxY".split(" ");
const STAND="100,32 100,50 100,100 88,74 84,98 112,74 116,98 92,132 88,165 108,132 112,165";
const SQUAT="100,62 98,80 86,122 118,92 142,90 122,96 146,96 122,128 104,165 126,132 114,165";
const EX=[ // [tên, nhịp ms, tư thế A, tư thế B, đạo cụ, các bước]
["Đi bộ nhanh",1100,"104,32 102,50 100,100 88,72 82,96 114,72 128,90 112,130 128,165 90,134 72,162","104,32 102,50 100,100 114,72 128,90 88,72 82,96 90,134 72,162 112,130 128,165","",["Lưng thẳng, mắt nhìn trước","Chạm đất bằng gót rồi cuộn lên mũi chân","Đánh tay tự nhiên, thở đều"]],
["Chạy bộ",650,"116,34 110,52 98,98 88,70 108,84 130,70 146,54 130,116 142,150 80,128 50,126","116,34 110,52 98,98 130,70 146,54 88,70 108,84 80,128 50,126 130,116 142,150","",["Thân hơi đổ về trước","Tiếp đất nhẹ bằng giữa bàn chân","Khuỷu tay gập khoảng 90°"]],
["Đạp xe",900,"132,46 122,60 84,94 122,88 144,98 124,88 146,98 118,100 104,128 112,122 92,152","132,46 122,60 84,94 122,88 144,98 124,88 146,98 112,122 92,152 118,100 104,128",'<circle cx="52" cy="140" r="28"/><circle cx="154" cy="140" r="28"/><path d="M52 140L84 100H134L98 140H52M134 92L154 140" stroke-width="3"/>',["Chỉnh yên để gối hơi cong ở điểm thấp nhất","Giữ lưng thẳng, vai thả lỏng","Đạp tròn đều"]],
["Bơi lội",1400,"150,92 134,98 82,104 150,80 178,94 116,120 90,128 54,98 24,92 54,112 26,122","150,92 134,98 82,104 116,76 90,84 154,116 176,128 54,112 26,122 54,98 24,92",'<path d="M0 108q25-10 50 0t50 0t50 0t50 0" stroke-width="3" opacity=".5"/>',["Giữ thân nằm ngang mặt nước","Quạt tay luân phiên, đập chân từ hông","Nghiêng đầu sang bên để thở"]],
["Nhảy dây",600,"100,34 100,52 100,102 82,76 66,92 118,76 134,92 95,134 94,165 105,134 106,165","100,18 100,36 100,86 82,60 66,76 118,60 134,76 93,116 96,144 107,116 104,144",'<path d="M66 92Q100 250 134 92" stroke-width="2"/>',["Khuỷu sát thân, xoay dây bằng cổ tay","Bật thấp bằng mũi chân","Gối hơi chùng khi tiếp đất"]],
["Aerobic",900,STAND,"100,32 100,50 100,100 76,34 60,12 124,34 140,12 76,130 56,164 124,130 144,164","",["Bật tách chân, đưa tay lên cao","Bật khép chân, hạ tay","Giữ nhịp thở đều"]],
["Cầu lông",1200,"96,34 96,52 94,100 118,56 132,38 72,46 62,22 112,130 122,165 80,132 62,165","108,38 106,56 96,102 80,74 66,90 132,70 160,78 122,128 132,165 80,134 62,165",'<circle cx="176" cy="40" r="4"/>',["Đứng chân trước chân sau","Đưa vợt ra sau đầu","Vung tay, chuyển trọng tâm về trước"]],
["Nâng tạ",1800,"100,32 100,50 100,100 78,72 72,50 122,72 128,50 90,132 86,165 110,132 114,165","100,32 100,50 100,100 80,30 78,6 120,30 122,6 90,132 86,165 110,132 114,165","bar",["Bắt đầu với tạ nhẹ, siết bụng","Đẩy tạ lên, không ưỡn lưng","Hạ xuống chậm có kiểm soát"]],
["HIIT (squat bật nhảy)",900,SQUAT,"100,18 100,36 100,84 84,16 76,0 116,16 124,0 94,114 92,144 106,114 108,144","",["Hạ hông xuống như ngồi ghế","Bật nhảy, vươn tay lên","Tiếp đất nhẹ; làm 30 giây, nghỉ 30 giây"]],
["Leo cầu thang",1100,"92,36 90,54 82,100 76,78 88,96 104,76 112,94 112,104 112,138 80,134 74,165","118,12 116,30 112,76 130,52 142,70 98,54 90,74 116,108 116,138 128,90 142,114",'<path d="M40 166H96V140H126V116H160V92H196" stroke-width="3"/>',["Đặt cả bàn chân lên bậc","Đẩy người bằng gót chân trước","Giữ thân thẳng, vịn tay khi cần"]],
["Yoga (gập người)",4000,"100,32 100,50 100,100 84,28 92,6 116,28 108,6 94,132 92,165 106,132 108,165","138,124 128,112 92,96 132,138 130,162 140,136 140,162 94,132 92,165 106,132 108,165","",["Hít vào, vươn hai tay lên","Thở ra, gập từ hông; gối có thể chùng","Giữ 3 nhịp thở rồi cuộn lưng đứng dậy"]]];
let simId=0,playing=true,phase=0,last=0;
function draw(i){const[,, a,b,prop]=EX[i],A=a.split(/[ ,]/).map(Number),B=b.split(/[ ,]/).map(Number),t=(1-Math.cos(phase*2*Math.PI))/2;
  const p=[];for(let k=0;k<22;k+=2)p.push([A[k]+(B[k]-A[k])*t,A[k+1]+(B[k+1]-A[k+1])*t]);
  const L=(...j)=>`<polyline points="${j.map(n=>p[n].join(",")).join(" ")}"/>`;
  const extra=prop==="bar"?`<path d="M${p[4][0]-24} ${p[4][1]}H${p[6][0]+24}" stroke-width="4"/><path d="M${p[4][0]-24} ${p[4][1]-12}v24M${p[6][0]+24} ${p[6][1]-12}v24"/>`:prop;
  $("#sim").innerHTML=`<path d="M10 171H190" stroke-width="2" opacity=".35"/>${extra}<circle cx="${p[0][0]}" cy="${p[0][1]}" r="13"/>${L(1,2)}${L(1,3,4)}${L(1,5,6)}${L(2,7,8)}${L(2,9,10)}`}
function loop(now){if(!$("#dlg").open)return;if(playing)phase=(phase+Math.min(now-last,100)/EX[simId][1])%1;last=now;draw(simId);requestAnimationFrame(loop)}
function showSim(i,video){simId=i;phase=0;playing=true;$("#dplay").textContent="Tạm dừng";$("#dname").textContent=EX[i][0];$("#dyt").href="https://www.youtube.com/watch?v="+VID[i];
  $("#vid").hidden=!video;$("#sim").style.display=video?"none":"";$("#dsteps").hidden=$("#dplay").hidden=!!video;
  $("#vid").src=video?`https://www.youtube-nocookie.com/embed/${VID[i]}?autoplay=1`:"about:blank";
  $("#dsteps").innerHTML=EX[i][5].map(x=>`<li>${x}</li>`).join("");$("#dlg").showModal();last=performance.now();requestAnimationFrame(loop)}
$("#dplay").onclick=()=>{playing=!playing;$("#dplay").textContent=playing?"Tạm dừng":"Phát"};
$("#dx").onclick=()=>$("#dlg").close();$("#dlg").onclose=()=>$("#vid").src="about:blank";
const burn=k=>{S.burned+=k;renderToday();toast(`Đã ghi nhận đốt ${k} kcal`)};

const tile=f=>`<div class="tile t-${f.cat||"mine"}"><span>${em(f.name)}</span>${f.slug?`<img src="/static/foods/${f.slug}.jpg" alt="" loading="lazy" onerror="this.remove()">`:""}</div>`;
function renderFoods(){const q=$("#q").value.trim().toLowerCase(),A=all();
  const R=A.filter(f=>(cat==="all"||f.cat===cat)&&f.name.toLowerCase().includes(q));
  $("#ft").innerHTML=R.length?R.map(f=>`<div class="fc">${tile(f)}<div class="fb"><b>${esc(f.name)}</b><span class="mute">${esc(f.serving)}</span>
  <div class="fm"><span class="kc">${f.kcal} kcal</span><span class="mute">Đ${f.protein} · B${f.carb} · C${f.fat}</span></div>
  <button class="btn s" onclick="addFood(${A.indexOf(f)})">Thêm</button></div></div>`).join(""):'<p class="mute">Không tìm thấy món phù hợp.</p>'}

const TIPS=["Uống một ly nước trước bữa ăn giúp bạn no sớm hơn.","Ăn chậm, nhai kỹ: não cần khoảng 20 phút để nhận tín hiệu no.","Một nửa đĩa cơm nên là rau xanh.","Ngủ đủ 7–8 tiếng giúp kiểm soát cảm giác thèm ăn.","Đi bộ 10 phút sau bữa ăn giúp ổn định đường huyết.","Ưu tiên đạm ở bữa sáng để no lâu hơn.","Trái cây nguyên quả tốt hơn nước ép vì còn nhiều chất xơ.","Chuẩn bị sẵn đồ ăn nhẹ lành mạnh để tránh ăn vặt tùy hứng."];
$("#tip").textContent="💡 "+TIPS[new Date().getDate()%TIPS.length];
const H=()=>Object.values(S.hist),eaten=()=>S.log.reduce((a,x)=>a+x.kcal*x.n,0);
function streak(){let n=0,o=(S.hist[S.day]||{}).kcal>0?0:1;for(;;o++){const h=S.hist[dayKey(o)];if(h&&h.kcal>0)n++;else break}return n}
const pts=()=>H().reduce((a,h)=>a+(h.kcal>0?10:0)+(h.water>=8?5:0)+(h.burned>0?10:0)+(h.kcal>0&&h.kcal>=h.goal*.9&&h.kcal<=h.goal*1.1?15:0),0)+(S.qb||0)*2;
const BADGES=[["🔥","Chuỗi 3 ngày",()=>streak()>=3],["🏆","Chuỗi 7 ngày",()=>streak()>=7],["💧","Uống đủ 8 ly",()=>H().some(h=>h.water>=8)],
["🎯","Đúng mục tiêu",()=>H().some(h=>h.kcal>0&&h.kcal>=h.goal*.9&&h.kcal<=h.goal*1.1)],["💪","Đốt 300 kcal",()=>H().some(h=>h.burned>=300)],
["🧠","Đoán đúng 5 liên tiếp",()=>(S.qb||0)>=5],["⚖️","Theo dõi cân nặng",()=>S.weights.length>=2]];
function renderProgress(){const st=streak(),P=pts(),lv=Math.floor(P/100)+1;
  $("#heroChips").innerHTML=`<span class="pill">🔥 Chuỗi ${st} ngày</span><span class="pill">⭐ Cấp ${lv}</span>`;
  $("#lvl").innerHTML=`<div class="stats"><div><span>Cấp</span><b class="big">${lv}</b></div><div><span>Điểm</span><b class="big">${P}</b></div><div><span>Chuỗi ngày</span><b class="big">${st}</b></div></div><div class="bar2"><i style="width:${P%100}%"></i></div><p class="mute">Còn ${100-P%100} điểm để lên cấp ${lv+1}. Điểm đến từ ghi nhật ký, uống đủ nước, tập luyện và ăn đúng mục tiêu.</p>`;
  const D=[6,5,4,3,2,1,0].map(o=>[dayKey(o),S.hist[dayKey(o)]]),mx=Math.max(S.goal*1.2,...D.map(d=>d[1]?d[1].kcal:0));
  $("#bars").innerHTML=`<div class="bars"><div class="gl" style="bottom:${S.goal/mx*100}%"></div>`+D.map(([k,h])=>{const v=h?h.kcal:0;return`<div class="bc"><i title="${v} kcal" style="height:${v/mx*100}%;background:${v>S.goal*1.1?"var(--r)":v>0?"var(--g)":"var(--line)"}"></i></div>`}).join("")+
    `</div><div class="bl">`+D.map(([k])=>`<small>${k.slice(8)}/${k.slice(5,7)}</small>`).join("")+`</div><p class="mute">Đường nét đứt là mục tiêu ${S.goal} kcal.</p>`;
  const bs=BADGES.map(b=>[b,b[2]()]);
  $("#badges").innerHTML=bs.map(([b,ok])=>`<div class="bd ${ok?"on":""}"><span>${b[0]}</span><small>${b[1]}</small></div>`).join("");
  const nb=bs.filter(([b,ok])=>ok&&!S.bd.includes(b[1]));
  if(nb.length){if(S.bdInit)toast(`🏅 Huy hiệu mới: ${nb[0][0][1]}`);S.bd.push(...nb.map(([b])=>b[1]))}S.bdInit=1;
  const W=S.weights.slice(-12);
  if(W.length<2)$("#wchart").innerHTML='<p class="mute">Lưu ít nhất 2 lần cân nặng để xem biểu đồ.</p>';
  else{const lo=Math.min(...W.map(x=>x.w))-1,hi=Math.max(...W.map(x=>x.w))+1,P2=W.map((x,i)=>[20+i*360/(W.length-1),110-(x.w-lo)/(hi-lo)*100]),df=W[W.length-1].w-W[0].w;
    $("#wchart").innerHTML=`<svg viewBox="0 0 400 130" style="width:100%;max-width:520px"><polyline points="${P2.map(q=>q.join(",")).join(" ")}" fill="none" stroke="var(--g)" stroke-width="3" stroke-linejoin="round"/>`+
    P2.map((q,i)=>`<circle cx="${q[0]}" cy="${q[1]}" r="4.5" fill="var(--y)"><title>${W[i].d}: ${W[i].w} kg</title></circle>`).join("")+
    `</svg><p class="mute">Từ ${W[0].w} kg đến ${W[W.length-1].w} kg (${df>0?"+":""}${df.toFixed(1)} kg).</p>`}}
$("#wsave").onclick=()=>{const w=+$("#wi").value;if(!(w>=20&&w<=300)){toast("Nhập cân nặng từ 20 đến 300 kg");return}
  const e={d:S.day,w},i=S.weights.findIndex(x=>x.d===S.day);i>=0?S.weights[i]=e:S.weights.push(e);S.w=w;$("#ww").value=w;renderProgress();save();toast("Đã lưu cân nặng")};
$("#wi").value=S.w||"";

let Q=null;
function newQ(){const A=all(),f=A[Math.floor(Math.random()*A.length)],r=Math.round(f.kcal/10)*10,o=new Set([r]);
  while(o.size<4)o.add(Math.max(10,Math.round(r*(.4+Math.random()*1.4)/10)*10));
  Q={f,r,o:[...o].sort(()=>Math.random()-.5),done:false};renderQ()}
function renderQ(){const{f,o}=Q;$("#qscore").textContent=`Chuỗi đúng: ${S.qs||0} · Kỷ lục: ${S.qb||0}`;
  $("#qBox").innerHTML=`<div class="fc" style="max-width:240px;margin:auto">${tile(f)}<div class="fb"><b>${esc(f.name)}</b><span class="mute">${esc(f.serving)}</span></div></div><p style="text-align:center">Món này khoảng bao nhiêu kcal?</p><div class="opts">`+
  o.map(v=>`<button class="btn o" onclick="ans(${v},this)">${v}</button>`).join("")+`</div><div id="qres"></div>`}
function ans(v,b){if(Q.done)return;Q.done=true;const ok=v===Q.r;S.qs=ok?(S.qs||0)+1:0;S.qb=Math.max(S.qb||0,S.qs);
  document.querySelectorAll("#qBox .opts button").forEach(x=>{if(+x.textContent===Q.r)x.classList.add("ok");else if(x===b)x.classList.add("bad")});
  $("#qres").innerHTML=`<p style="text-align:center">${ok?"🎉 Chính xác!":"😅 Chưa đúng."} Thực tế là ${Q.f.kcal} kcal.</p><div style="text-align:center"><button class="btn" onclick="newQ()">Câu tiếp theo</button></div>`;
  $("#qscore").textContent=`Chuỗi đúng: ${S.qs} · Kỷ lục: ${S.qb}`;renderProgress();save()}

function spin(){clearInterval(window.sp);const A=all(),left=S.goal-eaten()+S.burned,pool=A.filter(f=>f.kcal<=Math.max(left,150)),el=$("#spinOut");let n=0;
  window.sp=setInterval(()=>{const f=pool[Math.floor(Math.random()*pool.length)];
    if(++n<15){el.innerHTML=`<div class="spinem">${em(f.name)}</div><b>${esc(f.name)}</b>`;return}
    clearInterval(window.sp);
    el.innerHTML=`<div class="fc" style="max-width:240px;margin:auto;text-align:left">${tile(f)}<div class="fb"><b>${esc(f.name)}</b><span class="mute">${esc(f.serving)}</span><div class="fm"><span class="kc">${f.kcal} kcal</span></div><button class="btn s" onclick="$('#mealSel').value=$('#spMeal').value;addFood(${A.indexOf(f)})">Thêm vào nhật ký</button></div></div><p class="mute">Hôm nay còn khoảng ${Math.max(0,Math.round(left))} kcal.</p>`},90)}

$("#kcal").value=S.goal;renderChips();renderToday();
// --- tài khoản & lưu thông tin cơ thể
const PF=["sex","age","height","weight","activity","gl"];
PF.forEach(id=>{const e=$("#"+id);if(S.prof&&S.prof[id])e.value=S.prof[id];e.onchange=()=>{S.prof=S.prof||{};PF.forEach(k=>S.prof[k]=$("#"+k).value);save()}});
const enter=data=>{if(data)localStorage.setItem("calo",data);sessionStorage.setItem("pulled","1");location.reload()};
const auth=async path=>{const[ok,d]=await post(path,{name:$("#au").value,password:$("#ap").value});
  if(!ok){$("#aErr").textContent=d.error;return}
  if(d.data)enter(d.data);else{synced=true;await push();enter()}};
$("#login").onclick=()=>auth("/api/login");$("#reg").onclick=()=>auth("/api/register");
$("#logout").onclick=async()=>{await push();await post("/api/logout",{});localStorage.removeItem("calo");sessionStorage.removeItem("pulled");location.reload()};
fetch("/api/me").then(r=>r.json()).then(d=>{if(!d.name)return;
  if(!sessionStorage.getItem("pulled")&&d.data){enter(d.data);return}
  synced=true;save();$("#aname").textContent=d.name;$("#authOut").hidden=true;$("#authIn").hidden=false});
// --- thực đơn theo bệnh. Mã bệnh: g gút, t tim mạch, h huyết áp, v viêm gan, d tiểu đường, m mỡ máu, s dạ dày
const ILL={g:["Gút","Tránh nội tạng, hải sản nhiều purin, nước hầm xương, bia rượu và nước ngọt. Hạn chế thịt đỏ. Uống đủ nước (hỏi bác sĩ nếu có bệnh thận hoặc tim)."],
t:["Tim mạch","Ăn nhạt, tăng rau, cá và đạm thực vật. Hạn chế mỡ động vật, đồ chiên, đồ chế biến sẵn."],
h:["Tăng huyết áp","Muối dưới 5 g mỗi ngày, tính cả nước mắm và nước chấm. Tránh dưa cà muối, đồ hộp."],
v:["Viêm gan","Kiêng tuyệt đối rượu bia. Ăn đủ chất, ít dầu mỡ. Không tự dùng thuốc, lá, sản phẩm \"giải độc gan\". Xơ gan cần chế độ riêng theo bác sĩ."],
d:["Tiểu đường","Không bỏ hẳn tinh bột mà chia đều khẩu phần. Ưu tiên gạo lứt, rau trước cơm; tránh đồ ngọt."],
m:["Mỡ máu cao","Hạn chế mỡ, da, nội tạng, đồ chiên. Tăng chất xơ và cá."],
s:["Đau dạ dày","Ăn đúng giờ, chia nhỏ bữa. Tránh chua, cay, rượu bia, cà phê khi đói."]};
// [tên món, mã bệnh KHÔNG nên ăn]
const DISH={sang:[["Cháo yến mạch thịt nạc băm",""],["Khoai lang luộc + sữa không đường",""],["Bánh mì nguyên cám + trứng luộc","h"],["Phở gà bỏ da, ít nước dùng","gh"],["Bún cá lóc ít muối","gs"],["Xôi đậu xanh","ds"],["Cháo đậu xanh bí đỏ",""]],
man:[["Ức gà luộc xé",""],["Cá lóc hấp gừng",""],["Đậu phụ sốt cà chua ít muối","s"],["Cá hồi áp chảo","g"],["Cá basa kho nhạt","g"],["Thịt heo nạc luộc",""],["Trứng hấp nấm","g"],["Đậu phụ hấp thịt nạc băm",""],["Thịt bò xào cần tây","g"],["Tôm hấp","gm"]],
rau:[["Bông cải xanh luộc",""],["Rau muống luộc","g"],["Bí xanh luộc",""],["Cải thìa hấp",""],["Đậu que xào ít dầu",""],["Dưa leo, cà rốt hấp",""],["Su su luộc",""]],
canh:[["Canh bí đao thịt nạc",""],["Canh mồng tơi nấu mướp",""],["Canh rau ngót thịt băm",""],["Canh bí đỏ","d"],["Canh cải xanh nấu gừng","s"],["Canh chua cá","gs"]],
phu:[["Táo",""],["Lê",""],["Thanh long",""],["Đu đủ chín",""],["Chuối chín","d"],["Sữa chua không đường",""],["Ổi (bỏ hạt)","s"],["Cam","s"]]};
let ills=new Set(S.ills||[]);
const drawIlls=()=>$("#ills").innerHTML=Object.entries(ILL).map(([k,v])=>`<button class="chip ${ills.has(k)?"on":""}" aria-pressed="${ills.has(k)}" data-k="${k}">${v[0]}</button>`).join("");drawIlls();
$("#ills").onclick=e=>{const k=e.target.dataset.k;if(!k)return;ills.has(k)?ills.delete(k):ills.add(k);S.ills=[...ills];save();drawIlls();$("#iOut").innerHTML=""};
$("#iGen").onclick=()=>{$("#iErr").textContent=ills.size?"":"Hãy chọn ít nhất một bệnh.";if(!ills.size)return;
  const P={};for(const k in DISH)P[k]=DISH[k].filter(d=>![...ills].some(c=>d[1].includes(c))).map(d=>d[0]).sort(()=>Math.random()-.5);
  const rice=ills.has("d")?"½–1 chén cơm gạo lứt":"1 chén cơm",pick=(k,n)=>P[k][n%P[k].length];
  $("#iOut").innerHTML=[...ills].map(k=>`<div class="tip"><b>${ILL[k][0]}:</b> ${ILL[k][1]}</div>`).join("")+
  Array.from({length:+$("#iSpan").value},(_,i)=>`<h3>Ngày ${i+1}</h3><table>${[["Sáng",pick("sang",i)],["Trưa",[rice,pick("man",2*i),pick("rau",2*i),pick("canh",2*i)].join(", ")],["Phụ",pick("phu",i)],["Tối",[rice,pick("man",2*i+1),pick("rau",2*i+1),pick("canh",2*i+1)].join(", ")]].map(r=>`<tr><th>${r[0]}</th><td>${r[1]}</td></tr>`).join("")}</table>`).join("")+
  '<p class="mute">Thực đơn chỉ để tham khảo, không thay thế chỉ định của bác sĩ. Người có bệnh thận, suy tim, xơ gan, đang mang thai hoặc đang dùng thuốc cần hỏi bác sĩ hay chuyên gia dinh dưỡng trước khi áp dụng.</p>'};
fetch("/api/foods").then(r=>r.json()).then(d=>{FOODS=d;renderFoods();newQ()});
</script></body></html>"""


@app.get("/")
def index():
    return PAGE


if __name__ == "__main__":
    app.run(debug=True)
