import json, urllib.parse, urllib.request, time, csv, datetime, os
PROXY = "http://127.0.0.1:1080"
op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
op.addheaders = [("User-Agent","SteamResearchBot")]
def get(url, tries=3):
    for i in range(tries):
        try:
            with op.open(url, timeout=45) as r: return json.loads(r.read().decode("utf-8"))
        except Exception:
            if i == tries-1: raise
            time.sleep(3)
def find_appid(name):
    d = get("https://store.steampowered.com/api/storesearch/?term=%s&cc=us&l=en" % urllib.parse.quote(name))
    it = d.get("items") or []
    return (it[0]["id"], it[0]["name"]) if it else (None, None)
def released(appid):
    d = get(f"https://store.steampowered.com/api/appdetails?appids={appid}&cc=us&l=en")
    node = d.get(str(appid)) or {}
    return ((node.get("data") or {}).get("release_date") or {}).get("date", "") if node.get("success") else ""
def count(appid, lang, start, end):
    q = urllib.parse.urlencode({"input_json": json.dumps({"appid": appid, "languages":[lang],
        "purchase_type":1,"review_type":0,"filter":1,"num_per_page":1,"cursor":"*",
        "date_range_start":start,"date_range_end":end})})
    d = get(f"https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?{q}")
    return d["response"].get("total_matching")
S = int(datetime.datetime(2023,7,1,tzinfo=datetime.timezone.utc).timestamp())
E = int(datetime.datetime(2027,1,1,tzinfo=datetime.timezone.utc).timestamp())
names = ["Terraria","Baldur's Gate 3","Cyberpunk 2077","Hades","Cities: Skylines","No Man's Sky",
 "Civilization VI","Hollow Knight","Stardew Valley","Factorio","Elden Ring","Red Dead Redemption 2",
 "The Witcher 3","God of War","Sekiro","Hogwarts Legacy","Helldivers 2","Palworld","Valheim",
 "Kingdom Come Deliverance II","Disco Elysium","RimWorld","Project Zomboid","Black Myth Wukong",
 "Lost Soul Aside","Phantom Blade Zero","Tale of Immortal","Amazing Cultivation Simulator",
 "Dyson Sphere Program","Warm Snow","Naraka Bladepoint","Chinese Parents","FIST Forged in Shadow Torch",
 "Sands of Salzaar","Wuchang Fallen Feathers","Bright Memory Infinite"]
rows=[]
for n in names:
    try:
        appid, real = find_appid(n)
        if not appid: print(f"{n:38s} NO MATCH"); continue
        en = count(appid,"english",S,E); zh = count(appid,"schinese",S,E); rd = released(appid)
        rows.append({"query":n,"appid":appid,"name":real,"released":rd,"en_reviews":en,"zh_reviews":zh})
        print(f"{str(real)[:32]:33s} {appid:>9} {str(rd)[:13]:14s} en={en:>8,} zh={zh:>9,}")
    except Exception as e:
        print(f"{n:38s} ERR {type(e).__name__} {e}")
    time.sleep(0.9)
out = r"D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano\data\candidate_pool_v01.csv"
with open(out,"w",newline="",encoding="utf-8-sig") as f:
    w=csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print("\nsaved", out, len(rows), "games | total en:", f"{sum(r['en_reviews'] or 0 for r in rows):,}", "| total zh:", f"{sum(r['zh_reviews'] or 0 for r in rows):,}")
