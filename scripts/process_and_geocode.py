"""Parse, analyze, geocode, deduplicate, and score Space Tamnik Tokyo playlist data
collected via the official YouTube Data API v3.

Uses official Geospatial Information Authority of Japan (GSI) open address API
(https://msearch.gsi.go.jp/address-search/AddressSearch) and OpenStreetMap Photon
for geocoding restaurant addresses to real WGS84 coordinates.
"""

import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_PATH = os.path.join(BASE_DIR, "data", "youtube_official.json")
OUT_PATH = os.path.join(BASE_DIR, "data", "tokyo_restaurants.json")

# User's 4 primary Tokyo trip anchors
HUBS = {
    "sensoji": {"name": "센소지 · 아사쿠사", "short": "센소지", "lat": 35.714765, "lng": 139.796655},
    "harajuku": {"name": "하라주쿠 · 오모테산도", "short": "하라주쿠", "lat": 35.670168, "lng": 139.702687},
    "shinjuku": {"name": "신주쿠", "short": "신주쿠", "lat": 35.689592, "lng": 139.700413},
    "nerima": {"name": "해리포터 스튜디오 (네리마)", "short": "해리포터/네리마", "lat": 35.745340, "lng": 139.645800},
}

WARDS = {
    "shinjuku": "新宿区", "shibuya": "渋谷区", "taito": "台東区", "chuo": "中央区",
    "minato": "港区", "chiyoda": "千代田区", "toshima": "豊島区", "nerima": "練馬区",
    "nakano": "中野区", "suginami": "杉並区", "meguro": "目黒区", "setagaya": "世田谷区",
    "shinagawa": "品川区", "bunkyo": "文京区", "sumida": "墨田区", "koto": "江東区",
    "ota": "大田区", "kita": "北区", "arakawa": "荒川区", "itabashi": "板橋区",
    "adachi": "足立区", "katsushika": "葛飾区", "edogawa": "江戸川区",
    "musashino": "武蔵野市", "mitaka": "三鷹市", "chofu": "調布市", "fuchu": "府中市",
    "machida": "町田市", "hachioji": "八王子市", "hachijoji": "八王子市", "ome": "青梅市",
    "kokubunji": "国分寺市", "koganei": "小金井市", "kunitachi": "国立市", "tachikawa": "立川市",
    "nishitokyo": "西東京市", "kodaira": "小平市", "higashikurume": "東久留米市",
    "신주쿠": "新宿区", "시부야": "渋谷区", "다이토": "台東区", "주오": "中央区",
    "미나토": "港区", "치요다": "千代田区", "지요다": "千代田区", "도시마": "豊島区",
    "네리마": "練馬区", "나카노": "中野区", "스기나미": "杉並区", "메구로": "目黒区",
    "세타가야": "世田谷区", "시나가와": "品川区", "분쿄": "文京区", "스미다": "墨田区",
    "고토": "江東区", "오타": "大田区", "기타": "北区", "이타바시": "板橋区",
}

TOWNS = {
    "ginza": "銀座", "nihombashi": "日本橋", "nihonbashi": "日本橋", "tsukiji": "築地",
    "kyobashi": "京橋", "yaesu": "八重洲", "ningyocho": "人形町", "kayabacho": "茅場町",
    "kabutocho": "兜町", "tsukishima": "月島", "kachidoki": "勝どき", "shintomi": "新富",
    "hatchobori": "八丁堀", "higashinihombashi": "東日本橋", "bakurocho": "馬喰町",
    "kodenmacho": "小伝馬町", "muromachi": "室町", "honcho": "本町", "horidomecho": "堀留町",
    "tomizawacho": "富沢町", "hamacho": "浜町", "akashi": "明石町", "tsukuda": "佃",
    "nihombashikayabacho": "日本橋茅場町", "nihombashiningyocho": "日本橋人形町",
    "nihonbashikayabacho": "日本橋茅場町", "nihonbashiningyocho": "日本橋人形町",
    "nihombashimuromachi": "日本橋室町", "nihombashikabutocho": "日本橋兜町",
    "nihombashihoncho": "日本橋本町", "nihombashikoamicho": "日本橋小網町",
    "nihombashikakigaracho": "日本橋蛎殻町", "nihombashibakurocho": "日本橋馬喰町",
    "nihombashihamacho": "日本橋浜町", "nihombashikodenmacho": "日本橋小伝馬町",
    "nihombashihongokucho": "日本橋本石町", "nihombashihakozakicho": "日本橋箱崎町",
    "nihombashitomizawacho": "日本橋富沢町", "nihombashiyokoyamacho": "日本橋横山町",
    "nihombashikobunacho": "日本橋小舟町", "nihombashiodenmacho": "日本橋大伝馬町",
    "roppongi": "六本木", "azabujuban": "麻布十番", "nishiazabu": "西麻布", "higashiazabu": "東麻布",
    "minamiazabu": "南麻布", "motoazabu": "元麻布", "azabudai": "麻布台", "azabu": "麻布",
    "minamiaoyama": "南青山", "kitaaoyama": "北青山", "aoyama": "青山", "akasaka": "赤坂",
    "shimbashi": "新橋", "shinbashi": "新橋", "nishishinbashi": "西新橋", "nishishimbashi": "西新橋",
    "higashishinbashi": "東新橋", "toranomon": "虎ノ門", "hamamatsucho": "浜松町",
    "daimon": "大門", "shiba": "芝", "shibakoen": "芝公園", "shibadaimon": "芝大門",
    "mita": "三田", "shirokane": "白金", "shirokanedai": "白金台", "takanawa": "高輪",
    "daiba": "台場", "konan": "港南", "kaigan": "海岸", "shibaura": "芝浦",
    "미나미아오야마": "南青山", "기타아오야마": "北青山", "롯폰기": "六本木", "아자부": "麻布",
    "jingumae": "神宮前", "harajuku": "神宮前", "omotesando": "神宮前", "udagawacho": "宇田川町",
    "dogenzaka": "道玄坂", "jinnan": "神南", "shibuya": "渋谷", "ebisu": "恵比寿",
    "ebisuminami": "恵比寿南", "ebisunishi": "恵比寿西", "ebisuhigashi": "恵比寿東",
    "daikanyamacho": "代官山町", "daikanyama": "代官山町", "sarugakucho": "猿楽町",
    "yoyogi": "代々木", "tomigaya": "富ヶ谷", "uehara": "上原", "nishihara": "西原",
    "sendagaya": "千駄ヶ谷", "hiroo": "広尾", "hiro": "広尾", "maruyamacho": "円山町",
    "shoto": "松濤", "kamiyamacho": "神山町", "sakuragaokacho": "桜丘町",
    "nanpeidaicho": "南平台町", "hachiyamacho": "鉢山町", "sasazuka": "笹塚", "hatagaya": "幡ヶ谷",
    "honmachi": "本町", "motoyoyogicho": "元代々木町", "higashi": "東", "shinsencho": "神泉町",
    "진구마에": "神宮前", "하라주쿠": "神宮前", "우다가와초": "宇田川町", "도겐자카": "道玄坂", "에비스": "恵比寿",
    "kabukicho": "歌舞伎町", "shinjuku": "新宿", "nishishinjuku": "西新宿", "hyakunincho": "百人町",
    "okubo": "大久保", "kagurazaka": "神楽坂", "yotsuya": "四谷", "arakicho": "荒木町",
    "takadanobaba": "高田馬場", "waseda": "早稲田", "ichigaya": "市谷", "funamachi": "舟町",
    "saneicho": "三栄町", "tomihisacho": "富久町", "wakamatsucho": "若松町",
    "kitashinjuku": "北新宿", "shimoochiai": "下落合", "kamiochiai": "上落合",
    "nakaochiai": "中落合", "yaraicho": "矢来町", "tsukudocho": "筑土八幡町",
    "agebacho": "揚場町", "fukuromachi": "袋町", "tsukijimachi": "築地町", "akagimotomachi": "赤城元町",
    "신주쿠": "新宿", "가부키초": "歌舞伎町", "카구라자카": "神楽坂", "니시신주쿠": "西新宿",
    "asakusa": "浅草", "ueno": "上野", "kuramae": "蔵前", "yanaka": "谷中",
    "asakusabashi": "浅草橋", "komagata": "駒形", "kaminarimon": "雷門", "hanakawado": "花川戸",
    "nishiasakusa": "西浅草", "higashiueno": "東上野", "kitaueno": "北上野", "motoasakusa": "元浅草",
    "matsugaya": "松が谷", "torigoe": "鳥越", "kotobuki": "寿", "akihabara": "秋葉原",
    "taitou": "台東", "taito": "台東", "negishi": "根岸", "iriya": "入谷", "senzoku": "千束",
    "아사쿠사": "浅草", "우에노": "上野", "쿠라마에": "蔵前", "가미나리몬": "雷門",
    "marunouchi": "丸の内", "otemachi": "大手町", "yurakucho": "有楽町",
    "uchisaiwaicho": "内幸町", "uchisaiaicho": "内幸町",
    "kanda": "神田", "sotokanda": "外神田", "uchikanda": "内神田", "nishikanda": "西神田",
    "higashikanda": "東神田", "jinbocho": "神保町", "kandajinbocho": "神田神保町",
    "kandasudacho": "神田須田町", "kandaawajicho": "神田淡路町", "kandamisakicho": "神田三崎町",
    "kandataecho": "神田多町", "kandakajicho": "神田鍛冶町", "kandasakumacho": "神田佐久間町",
    "kandatsukasamachi": "神田司町", "kandaogawamachi": "神田小川町", "kandanishikicho": "神田錦町",
    "kandasurugadai": "神田駿河台", "kandamitoshirocho": "神田美土代町", "kandakitamachi": "神田北乗物町",
    "iidabashi": "飯田橋", "kudankita": "九段北", "kudanminami": "九段南", "kojimachi": "麹町",
    "nagatacho": "永田町", "kasumigaseki": "霞が関", "fujimi": "富士見", "misakicho": "神田三崎町",
    "iwamotocho": "岩本町", "kajicho": "鍛冶町", "마루노우치": "丸の内", "유라쿠초": "有楽町", "칸다": "神田",
    "ikebukuro": "池袋", "higashiikebukuro": "東池袋", "nishiikebukuro": "西池袋",
    "minamiikebukuro": "南池袋", "kitaikebukuro": "北池袋", "sugamo": "巣鴨", "otsuka": "大塚",
    "minamiotsuka": "南大塚", "kitaotsuka": "北大塚", "komagome": "駒込", "mejiro": "目白",
    "zoshigaya": "雑司が谷", "kanamecho": "要町", "senkawa": "千川",
    "nerima": "練馬", "toshimaen": "練馬", "kasugacho": "春日町", "sakuradai": "桜台",
    "ekoda": "栄町", "shakujii": "石神井町", "oizumi": "東大泉", "hikarigaoka": "光が丘",
    "nakano": "中野", "higashinakano": "東中野", "nogata": "野方", "numabukuro": "沼袋",
    "arai": "新井", "yayoi": "弥生町", "chuo": "中央",
    "koenji": "高円寺", "koenjiminami": "高円寺南", "koenjikita": "高円寺北",
    "asagaya": "阿佐谷", "asagayaminami": "阿佐谷南", "asagayakita": "阿佐谷北",
    "ogikubo": "荻窪", "kamiogi": "上荻", "nishiogi": "西荻", "nishiogiminami": "西荻南", "nishiogikita": "西荻北",
    "shimotakaido": "下高井戸", "hamadayama": "浜田山", "eifuku": "永福", "horinouchi": "堀ノ内", "izumi": "和泉",
    "hongo": "本郷", "koraku": "後楽", "kasuga": "春日", "koishikawa": "小石川", "nezu": "根津",
    "sendagi": "千駄木", "yushima": "湯島", "hakusan": "白山", "suido": "水道", "otowa": "音羽",
    "sekiguchi": "関口", "honkomagome": "本駒込", "kohinata": "小日向",
    "oyama": "大山町", "oyamacho": "大山町", "itabashi": "板橋", "narimasu": "成増", "kamiitabashi": "上板橋", "tokiwadai": "常盤台",
    "aobadai": "青葉台", "kamimeguro": "上目黒", "nakameguro": "中目黒", "meguro": "目黒",
    "shimomeguro": "下目黒", "jiyugaoka": "自由が丘", "gakugeidaigaku": "鷹番", "takaban": "鷹番",
    "yutenji": "祐天寺", "gohongi": "五本木", "himonya": "碑文谷", "ohashi": "大橋", "higashiyama": "東山",
    "yakumo": "八雲", "tairamachi": "平町", "nakane": "中根", "midorigaoka": "緑が丘",
    "sangenjaya": "三軒茶屋", "shimokitazawa": "北沢", "kitazawa": "北沢", "daizawa": "代沢",
    "taishido": "太子堂", "ikejiri": "池尻", "mishuku": "三宿", "komazawa": "駒沢",
    "futakotamagawa": "玉川", "tamagawa": "玉川", "kyodo": "経堂", "chitosefunabashi": "桜丘",
    "gotokuji": "豪徳寺", "setagaya": "世田谷", "okusawa": "奥沢", "todoroki": "等々力", "yoga": "用賀",
    "sakurashinmachi": "桜新町", "umegaoka": "梅丘", "seijo": "成城", "matsubara": "松原", "wakabayashi": "若林",
    "gotanda": "五反田", "higashigotanda": "東五反田", "nishigotanda": "西五反田",
    "osaki": "大崎", "oimachi": "東大井", "higashioi": "東大井", "minamioi": "南大井",
    "koyama": "小山", "ebara": "荏原", "togoshi": "戸越", "kamiosaki": "上大崎", "kitashinagawa": "北品川",
    "kamata": "蒲田", "nishikamata": "西蒲田", "omori": "大森", "omorikita": "大森北", "denenchofu": "田園調布",
    "oshiage": "押上", "narihira": "業平", "chitose": "千歳", "kinshi": "錦糸", "kotobashi": "江東橋", "ryogoku": "両国",
    "azumabashi": "吾妻橋", "higashikomagata": "東駒形", "mukojima": "向島", "honjo": "本所", "midori": "緑",
    "kiyosumi": "清澄", "shirakawa": "白河", "miyoshi": "三好", "monzennakacho": "門前仲町",
    "tomioka": "富岡", "toyosu": "豊洲", "kiba": "木場", "kameido": "亀戸", "ojima": "大島", "morishita": "森下",
    "kichijoji": "吉祥寺", "kichijojihoncho": "吉祥寺本町", "kichijojiminamicho": "吉祥寺南町", "kichijojikitamachi": "吉祥寺北町",
    "nishikubo": "西久保", "nakacho": "中町", "sakai": "境", "shimorenjaku": "下連雀", "kamirenjaku": "上連雀",
    "tateishi": "立石", "kameari": "亀有", "shinkoiwa": "新小岩", "koiwa": "小岩", "kasai": "葛西", "funabori": "船堀",
    "akabane": "赤羽", "oji": "王子", "tabata": "田端", "jujo": "十条",
    "nippori": "西日暮里", "nishinippori": "西日暮里", "higashinippori": "東日暮里", "minamisenju": "南千住", "machiya": "町屋",
    "kitasenju": "千住", "senju": "千住", "ayase": "綾瀬",
    "yokohama": "横浜市", "kamakura": "鎌倉市", "kawasaki": "川崎市", "matsudo": "松戸市",
    "chiba": "千葉市", "saitama": "さいたま市", "kawagoe": "川越市", "fujisawa": "藤沢市",
    "zushi": "逗子市", "odawara": "小田原市", "hatsuzawamachi": "初沢町",
    "이케부쿠로": "池袋", "나카노": "中野", "키치조지": "吉祥寺", "긴자": "銀座", "니혼바시": "日本橋",
}


def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def has_word(text: str, words: list[str]) -> bool:
    for w in words:
        if re.search(r"(?:^|[\s,/\(\)-])" + re.escape(w) + r"(?:$|[\s,/\(\)-])", text):
            return True
    return False


def to_gsi_query(addr: str):
    if not addr:
        return None
    jp_chars = len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", addr))
    if jp_chars >= 6 and ("東京" in addr or "都" in addr or "県" in addr or "区" in addr or "市" in addr):
        q = re.sub(r"Japan,?\s*", "", addr, flags=re.I)
        q = re.sub(r"〒\d{3}-\d{4}\s*", "", q)
        return q.strip()

    low = addr.lower().replace("−", "-").replace("–", "-").replace("—", "-")
    pref = "東京都"
    if has_word(low, ["kanagawa", "yokohama", "kamakura", "kawasaki", "zushi", "fujisawa", "odawara", "요코하마", "가마쿠라"]):
        pref = "神奈川県"
    elif has_word(low, ["chiba", "matsudo", "ichikawa", "funabashi", "urayasu", "치바"]):
        pref = "千葉県"
    elif has_word(low, ["saitama", "kawagoe", "omiya", "사이타마"]):
        pref = "埼玉県"
    elif has_word(low, ["shizuoka", "itō", "atami"]) or re.search(r"\bito\b", low):
        pref = "静岡県"

    ward_jp = ""
    for k, v in sorted(WARDS.items(), key=lambda x: -len(x[0])):
        if re.search(r"(?:^|[\s,])" + re.escape(k) + r"(?:\s*(?:city|ward|ku|-ku|구|시))?(?:$|[\s,])", low):
            ward_jp = v
            break

    town_jp = ""
    low_norm = re.sub(r"([a-z])-([a-z])", r"\1\2", low)
    for k, v in sorted(TOWNS.items(), key=lambda x: -len(x[0])):
        if re.search(r"(?:^|[\s,])" + re.escape(k) + r"(?:$|[\s,\d])", low_norm):
            town_jp = v
            break

    nums = ""
    m = re.search(r"(\d+)\s*(?:chome|丁目)\s*[-\s,]*(\d+)(?:\s*[-\s]+(\d+))?", low)
    if m:
        nums = f"{m.group(1)}-{m.group(2)}" + (f"-{m.group(3)}" if m.group(3) else "")
    else:
        m = re.search(r"\b(\d{1,2})\s*-\s*(\d{1,2})(?:\s*-\s*(\d{1,2}))?\b", low)
        if m:
            nums = f"{m.group(1)}-{m.group(2)}" + (f"-{m.group(3)}" if m.group(3) else "")

    if ward_jp or town_jp:
        return f"{pref}{ward_jp}{town_jp}{nums}"
    return None


def gsi_geocode(q: str):
    if not q:
        return None
    try:
        url = "https://msearch.gsi.go.jp/address-search/AddressSearch?q=" + urllib.parse.quote(q)
        with urllib.request.urlopen(url, timeout=4) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        if res:
            c = res[0]["geometry"]["coordinates"]
            return {"lat": round(c[1], 6), "lng": round(c[0], 6), "matched": res[0].get("properties", {}).get("title", ""), "src": "gsi"}
    except Exception:
        pass
    return None


def photon_geocode(q: str):
    if not q:
        return None
    try:
        url = "https://photon.komoot.io/api/?limit=1&q=" + urllib.parse.quote(q)
        req = urllib.request.Request(url, headers={"User-Agent": "TokyoTamnikGuide/1.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        feats = res.get("features", [])
        if feats:
            c = feats[0]["geometry"]["coordinates"]
            if 34.5 < c[1] < 36.5 and 138.5 < c[0] < 140.9:
                return {"lat": round(c[1], 6), "lng": round(c[0], 6), "matched": feats[0].get("properties", {}).get("name", ""), "src": "photon"}
    except Exception:
        pass
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIR_OPENER = urllib.request.build_opener(_NoRedirect)


def resolve_gmaps(url: str):
    if not url or "..." in url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            _NO_REDIR_OPENER.open(req, timeout=4)
            return None
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location", "")
            if not loc:
                return None
            m = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", loc) or re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", loc)
            if m:
                return {"lat": round(float(m.group(1)), 6), "lng": round(float(m.group(2)), 6), "final_url": loc, "src": "gmaps"}
            req2 = urllib.request.Request(loc, headers={"User-Agent": "Mozilla/5.0"})
            try:
                _NO_REDIR_OPENER.open(req2, timeout=4)
            except urllib.error.HTTPError as e2:
                loc2 = e2.headers.get("Location", "")
                m2 = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", loc2) or re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", loc2)
                if m2:
                    return {"lat": round(float(m2.group(1)), 6), "lng": round(float(m2.group(2)), 6), "final_url": loc2, "src": "gmaps"}
    except Exception:
        pass
    return None


def normalize_name(s: str) -> str:
    return re.sub(r"[\s\[\]\(\)（）·•\-\.,'\"!@#&/]+", "", (s or "").lower())


def classify_genre(title: str, desc: str, store: str, menu: str):
    head = f"{title} {store} {menu}".lower()
    full = f"{head} {(desc or '')[:220].lower()}"

    is_matcha = any(k in full for k in ["말차", "녹차", "matcha", "抹茶", "우지말차", "호지차"])

    if "두바이 쫀득 스시" in head:
        return "디저트·푸딩·카페", is_matcha
    if "수달 카페" in head or "동물공원" in head:
        return "체험·기타", False
    if "와규" in title and "말차" in title:
        return "고기·와규·카츠", True
    if any(k in head for k in ["카레", "커리", "curry"]):
        return "양식·철판·일품", is_matcha
    if any(k in head for k in ["로바타", "ろばた", "이자카야", "맥주", "beer", "사케", "바 센티폴리아", "도쿄 바", "포장마차", "오뎅", "izakaya", "sake"]):
        if "라멘" not in title:
            return "이자카야·바", is_matcha

    # 1. Ramen / Noodles
    if any(k in head for k in ["라멘", "츠케멘", "소바", "우동", "야끼소바", "야키소바", "마제소바", "탄탄멘", "ramen", "tsukemen", "udon", "soba", "蕎麦", "麺", "らーめん", "ラーメン"]):
        return "라멘·면", is_matcha

    # 2. Matcha Dessert
    if is_matcha and any(k in full for k in ["아이스크림", "소프트", "빙수", "푸딩", "파르페", "라떼", "라테", "케이크", "치즈케이크", "타르트", "티라미수", "브륄레", "크레페", "크레이프", "모찌", "와라비", "도넛", "초콜릿", "디저트", "차야", "茶", "카페", "팬케이크", "바움쿠헨", "몽블랑", "슈크림", "쿠키"]):
        return "말차 디저트", True

    # 3. Sushi / Seafood
    if any(k in head for k in ["스시", "초밥", "참치", "카이센동", "해산물", "연어알", "이쿠라", "우니", "성게", "장어", "우나기", "킹크랩", "타라바게", "게 요리", "카니", "사시미", "텐동", "덴푸라", "튀김덮밥", "오이스터", "굴", "sushi", "鮨", "寿司", "unagi", "수산", "水産", "후지로", "가이세키"]):
        return "스시·해산물", is_matcha

    # 4. Meat / Wagyu / Tonkatsu / Yakiniku / Yakitori
    if any(k in head for k in ["와규", "야키니쿠", "야끼니꾸", "스테이크", "스키야키", "샤부샤부", "샤브샤브", "우설", "규카츠", "돈카츠", "돈가스", "돈까스", "카츠", "함박", "함바그", "육회", "소간", "규동", "불고기", "양고기", "징기스칸", "야키토리", "꼬치", "샤토브리앙", "살치살", "안창살", "wagyu", "yakiniku", "steak", "sukiyaki", "tonkatsu", "katsu", "hamburg", "焼肉", "牛"]):
        return "고기·와규·카츠", is_matcha

    # 5. Bakery / Donut / Mochi / Pancake / Sandwich / Crepe / Senbei
    if any(k in head for k in ["도넛", "도너츠", "모찌", "찹쌀떡", "다이후쿠", "와라비", "당고", "도라야키", "팬케이크", "팬케익", "빵", "베이커리", "샌드위치", "토스트", "크루아상", "슈크림", "쿠키슈", "크레이프", "크레페", "스콘", "카눌레", "바움쿠헨", "과일모찌", "타르트", "파이", "에클레어", "피낭시에", "센베", "donut", "pancake", "sandwich", "bakery", "croissant"]):
        return "베이커리·도넛·모찌", is_matcha

    # 6. Dessert / Pudding / Parfait / Ice cream / Cafe
    if any(k in head for k in ["푸딩", "파르페", "빙수", "아이스크림", "소프트", "케이크", "치즈케이크", "치케", "티라미수", "브륄레", "크렘브륄레", "몽블랑", "디저트", "초콜릿", "초코", "라떼", "라테", "커피", "젤라또", "샤베트", "복숭아", "멜론", "딸기", "망고", "고구마", "pudding", "parfait", "cake", "ice cream", "gelato", "coffee", "cafe", "喫茶", "プリン", "사테라", "헤케룬", "헷케룬", "오리온즈"]):
        return "디저트·푸딩·카페", is_matcha

    # 7. Western / Teppan / Burger / Pizza / Omurice / Monja / Egg
    if any(k in head for k in ["오므라이스", "오믈렛", "버거", "햄버거", "치즈버거", "피자", "파스타", "까르보나라", "철판", "오코노미야키", "몬자야키", "몬자", "만두", "교자", "딤섬", "중화", "마파두부", "계란말이", "달걀", "계란밥", "부침개", "omurice", "burger", "pizza", "teppan", "diner", "pasta", "bistro"]):
        return "양식·철판·일품", is_matcha

    if is_matcha:
        return "말차 디저트", True
    if any(k in full for k in ["푸딩", "파르페", "케이크", "디저트", "아이스크림", "카페"]):
        return "디저트·푸딩·카페", is_matcha
    if any(k in full for k in ["라멘", "소바", "우동", "츠케멘"]):
        return "라멘·면", is_matcha
    if any(k in full for k in ["와규", "스테이크", "돈카츠", "야키니쿠"]):
        return "고기·와규·카츠", is_matcha
    if any(k in full for k in ["스시", "오마카세", "해산물"]):
        return "스시·해산물", is_matcha
    return "양식·철판·일품", is_matcha


def is_meta_legend_comment(txt: str) -> bool:
    """Detect viewer comments that explain Space Tamnik's general BGM/verdict chart rather than this specific venue."""
    if any(h in txt for h in ["이사람 요약", "동구리 기준", "주인장의 특징", "주인장 취향", "심리 정리"]):
        return True
    eq_cnt = txt.count("=") + txt.count(":")
    gt_cnt = txt.count(">")
    tier_words = sum(1 for w in ["하울", "평범한 동구리", "정상적인 동구리", "기출변형", "키노피오", "야랄난", "어둠의", "심각한 오케스트라", "동글한동구리", "환상의동구리", "미심쩍은동구리"] if w in txt)
    return (eq_cnt >= 3 and tier_words >= 2) or (gt_cnt >= 2 and tier_words >= 2) or tier_words >= 3


def analyze_verdict_and_bgm(video: dict, primary_text: str, hof_match: dict | None):
    title = video.get("title", "")
    desc = primary_text or ""
    comments = video.get("comments", [])
    viewer_comments = [
        c for c in comments
        if "space_tamnik" not in c.get("author", "").lower() and "공간 탐닉" not in c.get("author", "")
    ]

    w_revisited = 0.0
    w_want_again = 0.0
    w_will_revisit = 0.0
    w_disappointed = 0.0
    w_mixed = 0.0
    w_no_want_again = 0.0

    w_dark_donguri = 0.0
    w_variant_donguri = 0.0
    w_normal_donguri = 0.0
    w_epic_non_donguri = 0.0
    donguri_mentions = 0
    donguri_evidence = []

    w_pos = 0.0
    w_neg = 0.0
    tips = set()

    eng_split = re.split(r"\n(?=[A-Z][a-zA-Z'’\s]{15,})", desc)
    kr_only = eng_split[0] if eng_split else desc

    desc_revisited = bool(re.search(r"또\s*먹으러|다시\s*찾|재방문|두\s*번째|세\s*번째|또\s*주문|단골", title + " " + kr_only))
    desc_will_revisit = bool(re.search(r"다시\s*오|다시\s*가|다음에도|또\s*오|또\s*갈|다시\s*방문|또\s*먹으러\s*갈", kr_only))
    desc_want_again = bool(re.search(r"또\s*먹고\s*싶|추천|강추|최고|일품|인생|세\s*손가락|1위|1등|만족", title + " " + kr_only))
    desc_disappointed = bool(re.search(r"실망했|실망스|기대에\s*못|별로였|비추|다시\s*안|재방문.*없", kr_only))
    desc_title_suspicious = bool(re.search(r"주문했더니\s*생겼던\s*일|괜찮아\s*보였던|맛있을\s*줄\s*알았던", title))

    if re.search(r"예약\s*(필수|제|필요|권장|한정)|reservation\s*required|완전\s*예약", desc, re.I):
        tips.add("예약 필요/권장")
    if re.search(r"웨이팅|줄\s*서|대기|오픈런|일일\s*\d+개\s*한정|한정\s*판매", desc):
        tips.add("웨이팅/한정 주의")
    if re.search(r"현금|캐쉬|cash\s*only", desc, re.I):
        tips.add("현금결제 확인")
    if re.search(r"이었던\s*것|폐업|이전", desc):
        tips.add("영업/이전 확인 필요")

    scored_comments = []

    for c in viewer_comments:
        txt = c.get("text", "").strip()
        likes = max(int(c.get("likeCount", 0) or 0), 0)
        w = 1.0 + math.log1p(likes) * 1.4

        if is_meta_legend_comment(txt):
            continue

        if re.search(r"또\s*먹으러\s*(?:다시\s*)?(?:온|갔|간|왔|가는데|가서|와본)", txt):
            w_revisited += w * 1.6
        if re.search(r"또\s*먹으러\s*(?:다시\s*)?갈|다시\s*갈\s*예정|다시\s*가고\s*싶", txt):
            w_will_revisit += w * 1.4

        if re.search(r"또\s*먹고\s*싶.*(?:없|부재|빠졌|아니)", txt) and not re.search(r"마지막.*또\s*먹고\s*싶|안심", txt):
            w_no_want_again += w * 1.8
            w_mixed += w * 1.2
        elif re.search(r"또\s*먹고\s*싶|또먹고\s*싶", txt):
            w_want_again += w * 1.3

        cleaned_neg = re.sub(r"내\s*자신에게\s*실망|편의점\s*[^\n]{0,12}맛없|실망할\s*뻔|거르는구나\s*했지만|맛이\s*없을\s*수가\s*없|그\s*맛없는\s*가게에선|그리워지네요|그립네", "", txt)
        if re.search(r"실망|개맛없|맛없|최악|가지마|다신\s*안|다시는\s*안|비추|극대노|화가\s*남|거르|걸러야", cleaned_neg):
            if not re.search(r"실망한\s*음식점만\s*모아", cleaned_neg):
                w_disappointed += w * 1.5
        if re.search(r"애매|아쉽|별로|호불호|무난|그저\s*그|그냥저냥|사먹을\s*정돈\s*x|굳이|창렬", cleaned_neg, re.I):
            if not re.search(r"별로\s*안\s*좋아했는데|브금이\s*바뀌니\s*아쉽", cleaned_neg):
                w_mixed += w * 1.1

        has_donguri = bool(re.search(r"동그리|동구리|도토리|동그리오|동구리오", txt))
        # Ignore nostalgic references to OTHER videos' angry Donguri!
        is_nostalgic_other = bool(re.search(r"그\s*맛없는\s*가게에선|그리워지네요|그립네|브금이\s*바뀌니|듣고\s*싶", txt))
        if has_donguri and not is_nostalgic_other:
            donguri_mentions += 1
            if re.search(r"(?:어둠의|야랄|빡친|키노피오)\s*동[그구]리[^\n]{0,14}(?:안|없|아니)", txt):
                w_variant_donguri += w * 0.8
                donguri_evidence.append((likes, "variant", txt))
            elif re.search(r"동[그구]리(?:도|가|는|송)?\s*(?:도\s*)?(?:없|아니|아닌|x|안\s*나|말고)", txt, re.I):
                if re.search(r"또\s*먹|맛집|존맛|개맛있|얼마나\s*맛있|인정|다시\s*갈|다시\s*온", txt):
                    w_epic_non_donguri += w * 1.8
                    donguri_evidence.append((likes, "epic", txt))
            elif re.search(r"어둠의|야랄|빡친|개빡친|키노피오|콧물|비염|화난|성난|흑화|심술|대노|실망의\s*동|실망한\s*동|목이\s*쉬|목쉰|기침", txt):
                w_dark_donguri += w * 2.2
                donguri_evidence.append((likes, "dark", txt))
            elif re.search(r"변형|기출|나히다|파바로티|전주만|전주|inst|한국어|미심쩍|이상한|느린|코맹맹|리믹스|오토튠|버전|직접\s*녹음|안\s*나오고", txt, re.I):
                w_variant_donguri += w * 1.8
                donguri_evidence.append((likes, "variant", txt))
            else:
                w_normal_donguri += w * 1.2
                donguri_evidence.append((likes, "normal", txt))
        elif re.search(r"하울|지브리|웅장한\s*(?:브금|음악|노래)|오케스트라", txt) and not is_nostalgic_other:
            if re.search(r"심각한\s*오케스트라|비장|화난|실망", txt):
                w_dark_donguri += w * 1.2
                donguri_evidence.append((likes, "dark", txt))
            else:
                w_epic_non_donguri += w * 1.3
                donguri_evidence.append((likes, "epic", txt))

        pos_hit = bool(re.search(r"맛있|존맛|찐맛집|미쳤|최고|저장|가고\s*싶|먹고\s*싶|꿀맛|극락|행복|대박|인생|추천|잘\s*먹|퀄리티|미친|부드럽|녹진|폭신|안심", cleaned_neg))
        neg_hit = bool(re.search(r"실망|맛없|별로|비추|창렬|애매|가지마|거르|웨이팅\s*너무|불친절|위생|최악|아쉽|짜다|느끼|딱딱", cleaned_neg))
        if pos_hit and not neg_hit:
            w_pos += w
        elif neg_hit and not pos_hit:
            w_neg += w * 1.25
        elif pos_hit and neg_hit:
            w_pos += w * 0.45
            w_neg += w * 0.55

        if likes >= 10:
            if re.search(r"웨이팅|줄\s*서|오픈런|\d시간\s*기다", txt):
                tips.add("웨이팅 주의(댓글)")
            if re.search(r"예약\s*필수|예약해야|예약\s*마감|10초\s*마감", txt):
                tips.add("예약 난이도 높음")
            if re.search(r"캐쉬\s*온리|현금만|현금\s*결제", txt):
                tips.add("현금결제 주의")

        info_bonus = 1.0
        if re.search(r"동그리|동구리|또\s*먹|실망|애매|가봤|다녀왔|웨이팅|예약|맛있|브금|존맛|찐맛집", txt):
            info_bonus += 0.9
        if 14 <= len(txt) <= 200:
            info_bonus += 0.5
        if len(txt) > 320 or len(txt) < 8:
            info_bonus *= 0.4
        scored_comments.append((math.log1p(likes + 1) * info_bonus, likes, c.get("author", ""), txt))

    bgm_status = "normal_other"
    bgm_label = "일반 BGM"
    if w_dark_donguri >= 6.0 and w_dark_donguri >= w_normal_donguri * 0.5:
        bgm_status = "dark_donguri"
        bgm_label = "어둠·빡친 동그리 (실망 시그널)"
    elif w_variant_donguri >= 5.0 and w_variant_donguri >= w_normal_donguri * 0.45:
        bgm_status = "variant_donguri"
        bgm_label = "변형 동그리 (애매·특이)"
    elif w_epic_non_donguri >= 5.5 and w_epic_non_donguri >= w_normal_donguri * 0.6:
        bgm_status = "epic_non_donguri"
        bgm_label = "비동그리·지브리/웅장 (극찬 시그널)"
    elif w_normal_donguri >= 4.0 and donguri_mentions >= 2:
        bgm_status = "original_donguri"
        bgm_label = "원조 동그리 (말차·디저트 호평)"

    explicit_rating = hof_match.get("explicit_rating") if hof_match else None
    is_hof = bool(hof_match and hof_match.get("is_hof"))

    if (
        (explicit_rating is not None and explicit_rating <= 2)
        or (bgm_status == "dark_donguri" and not is_hof)
        or (w_disappointed >= 14.0 and w_disappointed > w_want_again * 1.15 and not is_hof)
        or (desc_disappointed and w_disappointed >= 6.0)
        or (desc_title_suspicious and (w_disappointed >= 8.0 or bgm_status == "dark_donguri"))
    ):
        verdict = "disappointed"
        verdict_label = "실망 · 비추"
    elif (w_revisited >= 8.0 or desc_revisited) and w_disappointed < 12.0 and w_no_want_again < 10.0:
        verdict = "revisited"
        verdict_label = "또 먹으러 온 (재방문)"
    elif (w_no_want_again >= 10.0 and not is_hof):
        verdict = "mixed"
        verdict_label = "애매 · 호불호 ('또 먹고 싶은' 부재)"
    elif (w_will_revisit >= 8.0 or desc_will_revisit) and w_disappointed < 10.0:
        verdict = "will_revisit"
        verdict_label = "또 먹으러 갈 예정"
    elif (
        (w_no_want_again >= 8.0 and not is_hof)
        or (bgm_status == "variant_donguri" and w_mixed >= 7.0 and not is_hof)
        or (w_mixed >= 14.0 and w_mixed > w_want_again * 1.25 and not is_hof)
        or (explicit_rating == 3)
        or (desc_title_suspicious and w_mixed >= 6.0)
    ):
        verdict = "mixed"
        verdict_label = "애매 · 호불호"
    elif w_want_again >= 7.0 or (desc_want_again and w_disappointed < 8.0) or is_hof or (explicit_rating is not None and explicit_rating >= 4):
        verdict = "want_again"
        verdict_label = "또 먹고 싶은"
    else:
        verdict = "recommended"
        verdict_label = "호평 · 추천"

    total_sent = w_pos + w_neg
    raw_pos = (w_pos / total_sent) * 100.0 if total_sent > 0 else 75.0
    if verdict == "disappointed":
        sentiment_score = int(min(raw_pos, 42))
    elif verdict == "mixed":
        sentiment_score = int(min(max(raw_pos, 42), 70))
    elif verdict == "revisited" or is_hof:
        sentiment_score = int(max(raw_pos, 85))
    else:
        sentiment_score = int(min(max(raw_pos, 55), 99))

    if sentiment_score >= 85:
        sentiment_tier = "극찬"
    elif sentiment_score >= 70:
        sentiment_tier = "호평"
    elif sentiment_score >= 50:
        sentiment_tier = "호불호"
    else:
        sentiment_tier = "실망/주의"

    scored_comments.sort(key=lambda x: -x[0])
    top_comments = []
    seen_txt = set()
    if bgm_status != "normal_other" and donguri_evidence:
        wanted_tag = {
            "dark_donguri": "dark",
            "variant_donguri": "variant",
            "epic_non_donguri": "epic",
            "original_donguri": "normal",
        }.get(bgm_status)
        matched_ev = [e for e in donguri_evidence if e[1] == wanted_tag] or donguri_evidence
        matched_ev.sort(key=lambda x: -x[0])
        best_d = matched_ev[0]
        clean_d = re.sub(r"\s+", " ", best_d[2]).strip()[:180]
        top_comments.append({"author": "🎵 브금 판독 댓글", "likes": best_d[0], "text": clean_d})
        seen_txt.add(clean_d[:40])

    for _, likes, author, txt in scored_comments:
        clean = re.sub(r"\s+", " ", txt).strip()
        if clean[:40] in seen_txt:
            continue
        if len(clean) > 180:
            clean = clean[:177] + "..."
        top_comments.append({"author": author, "likes": likes, "text": clean})
        seen_txt.add(clean[:40])
        if len(top_comments) >= 3:
            break

    lines = [ln.strip() for ln in kr_only.split("\n") if ln.strip()]
    summary_lines = []
    for ln in lines:
        if ln.startswith("📍") or ln.startswith("[") or re.match(r"^[-•·]?\s*(위치|주소|영업|메뉴|주문\s*메뉴|Location|Hours|Menu|구매처)", ln):
            break
        summary_lines.append(ln)
    summary = " ".join(summary_lines)
    if len(summary) > 260:
        summary = summary[:257] + "..."

    return {
        "verdict": verdict,
        "verdictLabel": verdict_label,
        "isHof": is_hof,
        "hofSource": hof_match.get("from_title", "") if hof_match else "",
        "explicitRating": explicit_rating,
        "bgmStatus": bgm_status,
        "bgmLabel": bgm_label,
        "donguriMentions": donguri_mentions,
        "sentimentScore": sentiment_score,
        "sentimentTier": sentiment_tier,
        "tips": sorted(tips),
        "summary": summary,
        "topComments": top_comments,
    }


def assign_zone_and_hub(lat: float, lng: float, addr: str):
    dists = {k: round(haversine_km(lat, lng, h["lat"], h["lng"]), 2) for k, h in HUBS.items()}
    nearest_key = min(dists, key=dists.get)
    nearest_km = dists[nearest_key]

    low = (addr or "").lower()
    is_suburb = (
        has_word(low, ["yokohama", "kamakura", "kawasaki", "matsudo", "chiba", "saitama", "kawagoe", "fujisawa", "zushi", "odawara", "shizuoka", "tochigi", "itō", "hachioji", "hachijoji", "ome", "machida", "요코하마", "가마쿠라", "치바"])
        or lat < 35.55 or lat > 35.82 or lng < 139.53 or lng > 139.92
    )

    # Check explicit ward/area FIRST in clean non-overlapping priority order!
    if is_suburb:
        zone = "suburb"
        zone_label = "도쿄 근교"
        route_note = "도쿄 시내 외곽/근교 (일정 여유 시)"
    elif has_word(low, ["asakusa", "nishiasakusa", "taito", "kaminarimon", "kuramae", "ueno", "higashiueno", "sumida", "oshiage", "narihira", "ryogoku", "아사쿠사", "우에노", "다이토"]) or dists["sensoji"] <= 2.8:
        zone = "sensoji"
        zone_label = "센소지 · 아사쿠사권"
        route_note = f"센소지에서 {dists['sensoji']:.1f}km (도보/긴자선 바로 연계)"
    elif has_word(low, ["shinjuku", "kabukicho", "nishishinjuku", "hyakunincho", "okubo", "kagurazaka", "yotsuya", "takadanobaba", "신주쿠", "가부키초", "카구라자카"]) or dists["shinjuku"] <= 1.7:
        zone = "shinjuku"
        zone_label = "신주쿠권"
        route_note = f"신주쿠 중심 {dists['shinjuku']:.1f}km (오에도선 해리포터 이동 전후 최적)"
    elif has_word(low, ["jingumae", "harajuku", "omotesando", "minamiaoyama", "kitaaoyama", "aoyama", "shibuya", "udagawacho", "dogenzaka", "jinnan", "yoyogi", "sendagaya", "daikanyama", "ebisu", "하라주쿠", "진구마에", "시부야", "아오야마", "에비스", "센다가야"]) or dists["harajuku"] <= 2.2:
        zone = "harajuku"
        zone_label = "하라주쿠 · 오모테산도 · 시부야권"
        route_note = f"하라주쿠 중심 {dists['harajuku']:.1f}km (도보/야마노테선 1정거장)"
    elif has_word(low, ["nerima", "toshima", "ikebukuro", "higashiikebukuro", "nishiikebukuro", "minamiikebukuro", "mejiro", "itabashi", "nakano", "koenji", "asagaya", "ogikubo", "suginami", "kichijoji", "musashino", "네리마", "이케부쿠로", "나카노"]) or dists["nerima"] <= 7.0:
        zone = "nerima"
        zone_label = "네리마(해리포터) · 이케부쿠로권"
        if dists["nerima"] <= 4.5:
            route_note = f"해리포터 스튜디오 {dists['nerima']:.1f}km (초근접)"
        else:
            route_note = f"해리포터 스튜디오 {dists['nerima']:.1f}km (세이부선/오에도선 연계)"
    else:
        zone = "corridor"
        if has_word(low, ["ginza", "chuo", "nihombashi", "nihonbashi", "tsukiji", "marunouchi", "chiyoda", "kanda", "yurakucho", "uchisaiwaicho", "긴자", "니혼바시", "마루노우치"]):
            zone_label = "긴자 · 도쿄역 · 니혼바시 (긴자선 환승축)"
            route_note = "센소지↔하라주쿠·신주쿠 긴자선 중간 경유 최적"
        elif has_word(low, ["roppongi", "azabu", "azabujuban", "nishiazabu", "minato", "shimbashi", "shinbashi", "nishishinbashi", "toranomon", "akasaka", "롯폰기", "아자부"]):
            zone_label = "롯폰기 · 아자부 · 미나토구"
            route_note = f"하라주쿠 {dists['harajuku']:.1f}km / 오에도선·히비야선 연계"
        elif has_word(low, ["meguro", "nakameguro", "aobadai", "jiyugaoka", "setagaya", "shimokitazawa", "sangenjaya"]):
            zone_label = "나카메구로 · 세타가야"
            route_note = f"하라주쿠·시부야 남쪽 {dists['harajuku']:.1f}km"
        else:
            zone_label = "도쿄 도심 기타"
            route_note = f"{HUBS[nearest_key]['short']}에서 {nearest_km:.1f}km"

    return {
        "zone": zone,
        "zoneLabel": zone_label,
        "nearestHub": nearest_key,
        "nearestHubName": HUBS[nearest_key]["short"],
        "nearestKm": nearest_km,
        "dists": dists,
        "routeNote": route_note,
    }


VERDICT_RANK = {
    "revisited": 6,
    "will_revisit": 5,
    "want_again": 4,
    "recommended": 3,
    "mixed": 2,
    "disappointed": 1,
}


def canonical_store_key(rec: dict) -> str:
    sn = rec["storeName"].lower()
    aliases = [
        ("orions", ["오리온즈", "orions", "オリオンズ"]),
        ("centifolia", ["센티폴리아", "centifolia"]),
        ("hekkelun", ["헤케룬", "헷케룬", "hekkelun", "hekkerun", "ヘッケルン"]),
        ("ten_and", ["파티세리 텐", "patisserie ten", "텐&"]),
        ("sweet_check", ["sweet check"]),
        ("by_the_way", ["by the way"]),
        ("cococino", ["cococino", "코코치노"]),
        ("cha_no_oto", ["차 노 오토", "cha no oto", "茶ノ音"]),
        ("hirokiya_shinjuku", ["히로키야 신주쿠", "hirokiya shinjuku"]),
        ("hirokiya_roppongi", ["히로키야 롯폰기", "hirokiya roppongi"]),
        ("ushimitsu_shinjuku", ["신주쿠 우시미츠", "うしみつ"]),
        ("pudding_lab", ["pudding lab", "プリン研究所"]),
        ("chaya_itsuka", ["茶屋いつか", "chaya itsuka"]),
        ("benizuru", ["베니즈루", "紅鶴"]),
        ("andra", ["american diner andra"]),
        ("fujiro", ["스시 후지로", "不二楼"]),
        ("sakurai", ["ramen sakurai", "さくら井"]),
        ("mirai_suisan", ["미래수산", "みらい水産"]),
        ("hiiragi_ginza", ["hiiragi ginza", "ひいらぎ"]),
        ("dolce_tacubo_caffe", ["dolce tacubo caffe"]),
        ("dolce_tacubo_ginza", ["dolce tacubo ginza"]),
        ("mystar_base", ["mystar base"]),
        ("yakiniku_kappo_ryotei", ["yakiniku kappo"]),
        ("kinpeidou", ["kinpeidou", "金米堂"]),
        ("j_roppongi", ["j roppongi"]),
        ("chermside", ["chermside"]),
        ("shunyachan", ["슌야짱", "순야짱", "しゅんやっちゃん"]),
        ("mensho_district", ["mensho district"]),
        ("kotobukiseian_kamakura", ["코토부키세이안", "寿清庵"]),
        ("himokawa_ikebukuro", ["히모카와 키류", "himokawa kiryu"]),
        ("yakiniku_inoue_kichi", ["yakiniku inoue kichij", "야키니쿠 이노우에 기치조지"]),
        ("age3_harajuku", ["age.3"]),
    ]
    for key, pats in aliases:
        if any(p in sn for p in pats):
            return f"alias:{key}"
    norm = normalize_name(rec["storeName"])[:18]
    return f"geo:{norm}:{round(rec['lat'], 3)}:{round(rec['lng'], 3)}"


def merge_duplicate_venues(records: list[dict]) -> list[dict]:
    groups = {}
    order = []
    for r in records:
        k = canonical_store_key(r)
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(r)

    merged = []
    for k in order:
        items = groups[k]
        items.sort(key=lambda x: (-int(x["isHof"]), -VERDICT_RANK.get(x["verdict"], 0), x["index"]))
        primary = dict(items[0])

        shorts = []
        for it in sorted(items, key=lambda x: x["index"]):
            shorts.append({
                "id": it["id"],
                "title": it["title"],
                "menu": it["menu"],
                "views": it["views"],
                "likes": it["likes"],
                "publishedAt": it["publishedAt"],
                "verdict": it["verdict"],
                "verdictLabel": it["verdictLabel"],
                "bgmStatus": it["bgmStatus"],
                "bgmLabel": it["bgmLabel"],
                "youtubeUrl": it["youtubeUrl"],
                "summary": it["summary"],
            })

        primary["shortsCount"] = len(shorts)
        primary["shorts"] = shorts
        primary["totalViews"] = sum(it["views"] for it in items)
        primary["isHof"] = any(it["isHof"] for it in items)
        primary["isMatcha"] = any(it["isMatcha"] for it in items)

        bad = [it for it in items if it["verdict"] == "disappointed"]
        non_bad = [it for it in items if it["verdict"] != "disappointed"]
        if len(bad) == len(items):
            primary["verdict"] = "disappointed"
            primary["verdictLabel"] = "실망 · 비추"
            primary["sentimentScore"] = min(it["sentimentScore"] for it in items)
            primary["sentimentTier"] = "실망/주의"
        elif bad and len(bad) >= len(non_bad) and not primary["isHof"]:
            # Mixed/mostly disappointed multi-Short spot (like Kagurazaka Cococino!)
            primary["verdict"] = "mixed"
            primary["verdictLabel"] = "호불호 (메뉴별 편차·실망 영상 있음)"
            primary["bgmStatus"] = "dark_donguri"
            primary["bgmLabel"] = "어둠·빡친 동그리 (일부 메뉴 실망)"
            primary["sentimentScore"] = int(sum(it["sentimentScore"] for it in items) / len(items))
            primary["sentimentTier"] = "호불호"
        elif len(non_bad) >= 2 and primary["verdict"] in ("want_again", "recommended"):
            primary["tips"] = sorted(set(primary["tips"] + [f"영상 {len(shorts)}편 다회 리뷰"]))

        all_tips = set()
        for it in items:
            all_tips.update(it["tips"])
        primary["tips"] = sorted(all_tips)[:5]

        cmts = []
        seen_c = set()
        for it in items:
            for c in it["topComments"]:
                key_c = c["text"][:35]
                if key_c not in seen_c:
                    seen_c.add(key_c)
                    cmts.append(c)
        cmts.sort(key=lambda c: (-1 if "🎵" in c["author"] else 0, -c["likes"]))
        primary["topComments"] = cmts[:3]

        menus = []
        for it in items:
            if it["menu"] and it["menu"] not in menus:
                menus.append(it["menu"])
        primary["menu"] = " / ".join(menus[:2])

        best_name = max((it["storeName"] for it in items), key=lambda s: (len(s) <= 42, bool(re.search(r"[가-힣]", s)), len(s)))
        primary["storeName"] = best_name

        if not primary["hours"]:
            for it in items:
                if it["hours"]:
                    primary["hours"] = it["hours"]
                    break
        merged.append(primary)

    return merged


def main():
    raw = json.load(open(RAW_PATH, encoding="utf-8"))
    videos = raw["videos"]
    print(f"Loaded {len(videos)} official YouTube API videos.", flush=True)

    cache_path = os.path.join(BASE_DIR, "data", "geocode_cache.json")
    geo_cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}

    roundup_ids = set()
    hof_entries = []
    all_maps_urls = set()

    for v in videos:
        title = v.get("title", "")
        desc = v.get("description", "")
        creator_cmts = [
            c["text"] for c in v.get("comments", [])
            if "space_tamnik" in c.get("author", "").lower() or "공간 탐닉" in c.get("author", "")
        ]
        pin = creator_cmts[0] if creator_cmts else ""
        full_txt = (pin if len(pin) >= len(desc) else desc) + "\n" + desc

        for u in re.findall(r"https://maps\.app\.goo\.gl/[A-Za-z0-9]+", full_txt):
            all_maps_urls.add(u)

        is_ru = (
            any(k in title for k in ["족보", "맛집 정리", "간식 정리", "라멘 리스트", "3단계", "평점 매기기", "평점매기기", "노포들", "2025년의 또 먹고", "노포 음식점들"])
            or bool(re.search(r"\d+박\s*\d+끼", title))
        )
        if is_ru:
            roundup_ids.add(v["videoId"])
            src_txt = pin if len(pin) >= len(desc) else desc
            is_positive_hof = any(k in title for k in ["족보", "또 먹고 싶은", "재방문", "진심맛집", "노포"])
            for m in re.finditer(r"(?:^|\n)\s*(\d+)\.\s*([^\n]+)", src_txt):
                raw_name = m.group(2).strip()
                chunk = src_txt[m.end() : m.end() + 300]
                lm = re.search(r"https://maps\.app\.goo\.gl/[A-Za-z0-9]+", chunk)
                rating_m = re.search(r"(\d)\s*점\s*/\s*5점", raw_name + " " + chunk[:60])
                clean_name = re.sub(r"\(\s*\*?예약[^)]*\)|\(\d점/5점\)", "", raw_name).strip()
                hof_entries.append({
                    "from_video": v["videoId"],
                    "from_title": title,
                    "name": clean_name,
                    "norm": normalize_name(clean_name),
                    "maps_url": lm.group(0) if lm else "",
                    "is_hof": is_positive_hof,
                    "explicit_rating": int(rating_m.group(1)) if rating_m else None,
                })

    resolved_maps = {}
    if not geo_cache:
        print(f"Resolving {len(all_maps_urls)} Google Maps links...", flush=True)
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = {ex.submit(resolve_gmaps, u): u for u in all_maps_urls}
            for f in as_completed(futs):
                u = futs[f]
                res = f.result()
                if res:
                    resolved_maps[u] = res

    candidates = []
    skipped_conv = 0
    for v in videos:
        vid = v["videoId"]
        title = v.get("title", "")
        if vid in roundup_ids:
            continue
        if any(k in title for k in ["편의점", "자판기", "돈키호테", "스타벅스의 흔한", "일본 마트", "맥도널드", "곤약젤리", "미니 말차 푸딩", "젯테리아"]):
            skipped_conv += 1
            continue

        desc = v.get("description", "")
        creator_cmts = [
            c["text"] for c in v.get("comments", [])
            if "space_tamnik" in c.get("author", "").lower() or "공간 탐닉" in c.get("author", "")
        ]
        pin = creator_cmts[0] if creator_cmts else ""
        primary = pin if len(pin) >= len(desc) else desc
        secondary = desc if primary == pin else pin
        full = primary + "\n" + secondary

        store_name = ""
        for txt in [primary, secondary]:
            m = re.search(r"(?:📍\s*)?\[([^\]]{2,85})\]\s*\n\s*[-•·]?\s*(?:위치|주소|영업|Location|Hours)", txt)
            if m:
                store_name = m.group(1).strip()
                break
        if not store_name:
            for txt in [primary, secondary]:
                m = re.search(r"📍\s*\[?([^\]\n]{2,85})\]?", txt)
                if m and "http" not in m.group(1):
                    store_name = m.group(1).strip()
                    break
        if not store_name:
            for txt in [primary, secondary]:
                m = re.search(r"\[([^\]]{2,75})\]", txt)
                if m and "http" not in m.group(1):
                    store_name = m.group(1).strip()
                    break

        address = ""
        for txt in [primary, secondary]:
            m = re.search(r"[-•·]?\s*(?:위치|주소|구매처)\s*[:：]\s*([^\n]+)", txt)
            if m:
                address = m.group(1).strip()
                break
        if not address:
            for txt in [primary, secondary]:
                m = re.search(r"[-•·]?\s*Location\s*[:：]\s*([^\n]+)", txt)
                if m:
                    address = m.group(1).strip()
                    break

        hours = ""
        for txt in [primary, secondary]:
            m = re.search(r"[-•·]?\s*(?:영업|영업시간|운영|파르페 주문 가능 시간)\s*[:：]\s*([^\n]+)", txt)
            if m:
                hours = m.group(1).strip()
                break

        menu = ""
        for txt in [primary, secondary]:
            m = re.search(r"[-•·]?\s*(?:메뉴|주문\s*메뉴|가격)\s*[:：]\s*([^\n]+)", txt)
            if m:
                menu = m.group(1).strip()
                break

        if not store_name and not address:
            continue
        if "일본 전국" in address or "Shizuoka" in address:
            continue

        maps_url = ""
        for u in re.findall(r"https://maps\.app\.goo\.gl/[A-Za-z0-9]+", full):
            if u in resolved_maps:
                maps_url = u
                break

        candidates.append({
            "video": v,
            "primary": primary,
            "store_name": store_name or title,
            "address": address,
            "hours": hours,
            "menu": menu,
            "maps_url": maps_url,
        })

    def geocode_one(cand):
        vid = cand["video"]["videoId"]
        if vid in geo_cache:
            g = geo_cache[vid]
            return {**cand, "geo": {"lat": g["lat"], "lng": g["lng"], "src": "cache"}, "maps_url": cand["maps_url"] or (g.get("gmaps", "") if "maps.app.goo.gl" in g.get("gmaps", "") else "")}
        if cand["maps_url"] and cand["maps_url"] in resolved_maps:
            return {**cand, "geo": resolved_maps[cand["maps_url"]]}
        addr = cand["address"]
        if addr:
            gq = to_gsi_query(addr)
            if gq:
                res = gsi_geocode(gq)
                if res:
                    return {**cand, "geo": res}
        return {**cand, "geo": None}

    geocoded = [geocode_one(c) for c in candidates]
    geocoded.sort(key=lambda x: x["video"]["index"])

    records = []
    for item in geocoded:
        if not item["geo"]:
            continue
        v = item["video"]
        lat, lng = item["geo"]["lat"], item["geo"]["lng"]
        sn = item["store_name"]
        sn_norm = normalize_name(sn)

        # Match HOF / explicit rating strictly by store name overlap (avoids neighbor collisions!)
        hof_match = None
        for he in hof_entries:
            matched = len(he["norm"]) >= 5 and (he["norm"] in sn_norm or sn_norm in he["norm"])
            # Also match explicit rating video (#25) by dish keyword in title/menu if needed
            if not matched and he["explicit_rating"] is not None:
                dish = re.sub(r"\s+", "", he["name"])
                if len(dish) >= 4 and dish in re.sub(r"\s+", "", v["title"] + " " + item["menu"]):
                    matched = True
            if matched:
                if hof_match is None:
                    hof_match = dict(he)
                else:
                    if he["is_hof"]:
                        hof_match["is_hof"] = True
                        hof_match["from_title"] = he["from_title"]
                    if he["explicit_rating"] is not None:
                        hof_match["explicit_rating"] = he["explicit_rating"]

        genre, is_matcha = classify_genre(v["title"], item["primary"], sn, item["menu"])
        analysis = analyze_verdict_and_bgm(v, item["primary"], hof_match)
        zone_info = assign_zone_and_hub(lat, lng, item["address"])

        gmaps_link = item["maps_url"] or (
            "https://www.google.com/maps/search/?api=1&query="
            + urllib.parse.quote(f"{sn} {item['address']}".strip())
        )

        records.append({
            "id": v["videoId"],
            "index": v["index"],
            "title": v["title"],
            "storeName": sn,
            "address": item["address"],
            "hours": item["hours"],
            "menu": item["menu"],
            "lat": lat,
            "lng": lng,
            "genre": genre,
            "isMatcha": is_matcha,
            "views": v.get("viewCount", 0),
            "likes": v.get("likeCount", 0),
            "commentCount": v.get("commentCount", 0),
            "publishedAt": (v.get("publishedAt", "") or "")[:10],
            "youtubeUrl": f"https://www.youtube.com/shorts/{v['videoId']}",
            "googleMapsUrl": gmaps_link,
            **zone_info,
            **analysis,
        })

    merged = merge_duplicate_venues(records)

    # Also build official roundup links list for reference tab
    roundup_videos = []
    for v in videos:
        t = v.get("title", "")
        if any(k in t for k in ["족보", "맛집 정리", "라멘 리스트", "평점 매기기", "노포들", "2025년의 또 먹고"]):
            roundup_videos.append({
                "id": v["videoId"],
                "title": t,
                "views": v.get("viewCount", 0),
                "youtubeUrl": f"https://www.youtube.com/shorts/{v['videoId']}",
            })

    print("\n=== FINAL CLEAN MERGED DATASET ===", flush=True)
    print(f"Total single-venue Shorts mapped: {len(records)} -> Unique restaurants: {len(merged)}", flush=True)
    print("By zone:", Counter(r["zone"] for r in merged), flush=True)
    print("By genre:", Counter(r["genre"] for r in merged), flush=True)
    print("By verdict:", Counter(r["verdict"] for r in merged), flush=True)
    print("By BGM:", Counter(r["bgmStatus"] for r in merged), flush=True)
    print("HOF Official Picks:", sum(1 for r in merged if r["isHof"]), flush=True)
    print("Matcha spots:", sum(1 for r in merged if r["isMatcha"]), flush=True)

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "source": "YouTube Data API v3 (Official)",
                "playlistId": raw["playlistId"],
                "totalPlaylistVideos": raw["videoCount"],
                "totalSingleShorts": len(records),
                "uniqueVenues": len(merged),
                "hubs": HUBS,
                "roundups": roundup_videos,
                "venues": merged,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(f"Saved clean dataset to {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
