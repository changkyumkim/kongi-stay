"""
hotels.json 을 읽어서 사이트를 굽는다.

  index.html                 첫 화면. 몸무게·체고로 갈 수 있는 숙소를 위로 올린다.
  hotels/<slug>/index.html   숙소마다 상세 페이지 (사진 여러 장, 장단점, 규정 전부)
  sitemap.xml                검색엔진용 주소 목록

아고다 제휴는 2026-11 에 끝나서 아고다 사진·링크·API 를 모두 뺐다.
사진은 hotels.json 의 photos 에 사용 허락을 받은 것만 넣는다.

실행: python build.py            (실제 사이트용)
      python build.py --preview  (미리 보기용: 링크 끝에 index.html 을 붙인다)
"""
import os
import json
import html
import sys
import shutil
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
KST = timezone(timedelta(hours=9))
SITE_URL = "https://stay.pposi.kr/"
PREVIEW = "--preview" in sys.argv

# 방문 신호: stay.pposi.kr 에서 열렸을 때만, 같은 창에서 한 번만 t.pposi.kr 로 보낸다 (본문·쿠키·직접 만든 헤더 없음).
# f-string 이 아닌 보통 문자열이라 중괄호를 겹치지 않는다. 페이지마다 </body> 바로 앞에 {hit_js('home')} / {hit_js('hotel')} 로 넣는다.
# 네이버 여행 커넥트가 정해 준 문구를 그대로 쓴다 ("포스팅"만 "페이지"로).
AD_TEXT = "이 페이지는 네이버 여행 커넥트 활동의 일환으로, 예약 발생 시 수수료를 제공받습니다."

HIT_JS = "<script>(function(){try{if(location.hostname!=='stay.pposi.kr')return;try{if(sessionStorage.getItem('ph'))return;sessionStorage.setItem('ph','1')}catch(e){}var s='etc';try{s=(function(){var q=new URLSearchParams(location.search),u=(q.get('utm_source')||'').trim().toLowerCase();if(q.get('w')||u==='app')return'app';if(u){if(u==='naver')return'naver';if(u==='google')return'google';if(u==='instagram'||u==='insta')return'insta';if(u==='kakao')return'kakao';return'etc'}var a=navigator.userAgent||'';if(/KAKAOTALK/i.test(a))return'kakao';if(/Instagram/i.test(a))return'insta';if(/NAVER\\(inapp/i.test(a))return'naver';var r=document.referrer||'';if(!r)return'direct';var h=new URL(r).hostname.toLowerCase();if(h==='stay.pposi.kr')return'direct';if(h.indexOf('naver')>=0)return'naver';if(h.indexOf('google')>=0)return'google';if(h.indexOf('instagram')>=0)return'insta';if(h.indexOf('kakao')>=0)return'kakao';return'etc'})()}catch(e){s='etc'}if(['app','naver','google','insta','kakao','direct','etc'].indexOf(s)<0)s='etc';fetch('https://t.pposi.kr/api/hit/stay?s='+s+'&p=__PAGE__',{method:'POST',mode:'no-cors',keepalive:true,referrerPolicy:'strict-origin-when-cross-origin'}).catch(function(){})}catch(e){}})();</script>"


def hit_js(page):
    """방문 세는 스크립트. page 는 첫 화면 home, 숙소 상세 hotel (보내는 출처 s 는 브라우저에서 7가지 중 한 낱말로 정한다)."""
    if page not in ("home", "hotel"):
        raise ValueError(page)
    return HIT_JS.replace("__PAGE__", page)


def page_link(path):
    """폴더 주소. 미리 보기에서는 index.html 을 붙여 어디서 열어도 되게 한다."""
    if PREVIEW:
        return path + "index.html" if path.endswith("/") or path == "" else path
    return path


# ── 조각 ──────────────────────────────────────────────
def e(v):
    return html.escape(str(v)) if v is not None else ""


def won(n):
    return f"{int(n):,}"


def fact(label, value, missing="확인 필요"):
    if value is None or value == "":
        return (f'<div class="fact"><span>{label}</span>'
                f'<b class="none">{missing}</b></div>')
    return f'<div class="fact"><span>{label}</span><b>{value}</b></div>'


def json_ld(obj):
    s = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{s}</script>'


def place(h):
    city = (h.get("city") or "").strip()
    region = (h.get("region") or "").strip()
    if not region or region in city:
        return city
    return f"{region} {city}" if city else region


def limit_line(h):
    w, ht = h.get("max_weight_kg"), h.get("max_height_cm")
    out = []
    if h.get("weight_free"):
        out.append("몸무게 제한 없음")
    elif w is not None:
        out.append(f"{w:g}kg 이하")
    if ht is not None:
        out.append(f"체고 {ht:g}cm 이하")
    return " · ".join(out) if out else "몸무게 기준 확인 필요"


def facts(h):
    fee = None
    if h.get("extra_fee_krw") is not None:
        fee = (f'{won(h["extra_fee_krw"])}원'
               + (f' · {e(h["fee_unit"])}' if h.get("fee_unit") else "")) \
            if h["extra_fee_krw"] else "없음"
    dep = None
    if h.get("deposit_krw") is not None:
        dep = f'{won(h["deposit_krw"])}원' if h["deposit_krw"] else "없음"
    vac = None
    if h.get("vaccine_proof") is not None:
        vac = "필요" if h["vaccine_proof"] else "필요 없음"
    com = None
    if h.get("common_area_ok") is not None:
        com = "가능" if h["common_area_ok"] else "제한 있음"
    adv = None
    if h.get("advance_days") is not None:
        adv = f'{h["advance_days"]}일 전까지' if h["advance_days"] else "조건 없음"
    pets = f'{h["max_pets"]}마리' if h.get("max_pets") is not None else None
    return {"pets": pets, "fee": fee, "dep": dep, "vac": vac, "com": com, "adv": adv}


def data_wh(h):
    w = h.get("max_weight_kg")
    ht = h.get("max_height_cm")
    return (f'data-w="{w if w is not None else ""}" '
            f'data-h="{ht if ht is not None else ""}"')


def photos(h, base=""):
    """base: 페이지에서 사이트 맨 위까지의 상대 경로 ("" 또는 "../../")"""
    out = []
    for p in (h.get("photos") or []):
        src = p.get("src")
        if not src:
            continue
        if not src.startswith(("http://", "https://")):
            src = base + src.lstrip("/")
        out.append({**p, "src": src})
    return out


# ── 공통 모양 ─────────────────────────────────────────
CSS = """
:root{
  --paper:#F4F2EC; --card:#FFFFFF; --ink:#1C2321; --muted:#6E736F;
  --line:#DFDCD2; --sage:#3D6B5C; --sage-lt:#E8EFEB;
  --warn:#B4472F; --warn-lt:#FBEDE9; --tight:#9A6B1F; --tight-lt:#F7EFDE;
  --track:#C6C2B6;
}
*{box-sizing:border-box;margin:0;padding:0}
body{
  background:var(--paper);color:var(--ink);
  font-family:"Pretendard Variable",Pretendard,-apple-system,system-ui,sans-serif;
  font-feature-settings:"tnum" 1;line-height:1.6;
}
a{color:inherit}
.wrap{max-width:760px;margin:0 auto;padding:40px 20px 72px}
.head{margin-bottom:30px}
.head .brand{font-size:13px;font-weight:700;letter-spacing:.02em;color:var(--accent,var(--muted));margin:0 0 6px}
.head h1{font-size:clamp(26px,5vw,36px);font-weight:800;letter-spacing:-.035em;line-height:1.25}
.head p{color:var(--muted);font-size:14.5px;margin-top:10px;max-width:52ch}

.panel{background:var(--card);border:1px solid var(--line);border-radius:4px;padding:22px 22px 18px;margin-bottom:14px}
.dials{display:flex;gap:28px;flex-wrap:wrap}
.dial{flex:1 1 200px;min-width:180px}
.dial label{display:block;font-size:13px;color:var(--muted);margin-bottom:6px}
.dial .v{font-size:26px;font-weight:800;letter-spacing:-.02em;color:var(--sage)}
.dial .v small{font-size:13px;font-weight:600;color:var(--muted);margin-left:2px}
input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:34px;background:transparent;cursor:pointer;margin-top:4px}
input[type=range]:focus-visible{outline:2px solid var(--ink);outline-offset:4px}
input[type=range]::-webkit-slider-runnable-track{height:6px;background:var(--track);border-radius:3px}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:26px;height:26px;border-radius:50%;background:var(--sage);margin-top:-10px;border:3px solid var(--card);box-shadow:0 0 0 2px var(--sage)}
input[type=range]::-moz-range-track{height:6px;background:var(--track);border-radius:3px}
input[type=range]::-moz-range-thumb{width:20px;height:20px;border-radius:50%;background:var(--sage);border:3px solid var(--card);box-shadow:0 0 0 2px var(--sage)}
.hint{font-size:12.5px;color:var(--muted);margin-top:12px}
.count{margin-top:16px;padding-top:14px;border-top:1px solid var(--line);font-size:14.5px;font-weight:600}
.count b{color:var(--sage);font-size:18px}

.hotel{background:var(--card);border:1px solid var(--line);border-radius:4px;margin-bottom:14px;overflow:hidden;position:relative}
.hotel.no{opacity:.55}
.hotel.hide{display:none}
.hotel:hover{border-color:var(--muted)}
.hotel h2 a{text-decoration:none}
.hotel h2 a::after{content:"";position:absolute;inset:0}
.hotel h2 a:focus-visible{outline:none}
.hotel:focus-within{outline:2px solid var(--sage);outline-offset:2px}
.thumb{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;background:var(--line)}
.ph{display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#E6E3DA,#D8D5CA);color:var(--muted);font-size:13px;font-weight:600}
.thumb.ph{aspect-ratio:auto;height:110px}
.body{padding:20px 22px 22px}
.verdict{font-size:12.5px;font-weight:700;margin-bottom:9px;min-height:1em}
.verdict.ok{color:var(--sage)}
.verdict.tight{color:var(--tight)}
.verdict.no{color:var(--warn)}
.hotel h2{font-size:20px;font-weight:800;letter-spacing:-.025em}
.where{font-size:13px;color:var(--muted);margin-top:3px}
.limit{display:inline-block;font-size:13px;font-weight:700;margin-top:12px;padding:4px 12px;border-radius:3px;background:var(--sage-lt);color:var(--sage)}
.mini{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:12px;font-size:13px;color:#4A4F4B}
.mini b{font-weight:700;color:var(--ink)}
.more{display:inline-block;margin-top:14px;font-size:13.5px;font-weight:700;color:var(--sage)}

.facts{display:grid;grid-template-columns:repeat(2,1fr);gap:9px 24px;margin-top:17px;font-size:13.5px}
.fact{display:flex;justify-content:space-between;gap:10px;border-bottom:1px dotted var(--line);padding-bottom:5px}
.fact span{color:var(--muted)}
.fact b{font-weight:700;text-align:right}
.fact b.none{color:var(--muted);font-weight:500}
.blocked{font-size:13px;background:var(--warn-lt);color:#8A3423;padding:10px 13px;border-radius:3px;margin-top:15px}
.extra{font-size:13.5px;color:#4A4F4B;margin-top:6px}
.note{font-size:14px;color:#4A4F4B;margin-top:12px;line-height:1.75}
.tip{font-size:14px;font-weight:600;color:#2A2E2B;line-height:1.65;display:block;background:#F7E6A3;border-left:4px solid #DFB63F;padding:11px 13px;margin-top:15px}

.foldbtn{display:block;width:100%;margin:6px 0 14px;padding:13px 16px;background:transparent;border:1px dashed var(--line);border-radius:4px;color:var(--muted);font-family:inherit;font-size:13.5px;font-weight:600;cursor:pointer;text-align:center}
.foldbtn:hover{border-style:solid;color:var(--ink)}
.foldbtn[hidden]{display:none}
.foot{margin-top:30px;padding-top:18px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);line-height:1.8}

/* 상세 페이지 */
.back{display:inline-block;font-size:13.5px;font-weight:600;color:var(--muted);text-decoration:none;margin-bottom:18px}
.back:hover{color:var(--ink)}
.pic{position:relative;margin:14px 0}
.pic:first-of-type{margin-top:0}
.pic img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block;border-radius:4px;background:var(--line)}
.pic figcaption{position:absolute;right:8px;bottom:8px;font-size:11px;background:rgba(0,0,0,.55);color:#fff;padding:2px 7px;border-radius:3px}
.pic.ph{height:180px;border:1px dashed var(--line);border-radius:4px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;color:var(--muted);font-size:13px;font-weight:600;background:linear-gradient(135deg,#E6E3DA,#D8D5CA)}
.pic.ph small{font-weight:500;font-size:12px}
.title{margin-top:18px}
.title h1{font-size:clamp(24px,5vw,32px);font-weight:800;letter-spacing:-.03em;line-height:1.3}
.mine{margin-top:14px;padding:12px 14px;border-radius:4px;font-size:14px;font-weight:700;background:var(--sage-lt);color:var(--sage)}
.mine.no{background:var(--warn-lt);color:var(--warn)}
.mine.tight{background:var(--tight-lt);color:var(--tight)}
.mine a{font-weight:600}
.sec{background:var(--card);border:1px solid var(--line);border-radius:4px;padding:20px 22px;margin-top:14px}
.sec h2{font-size:16px;font-weight:800;letter-spacing:-.02em;margin-bottom:4px}
.pc{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.pc h3{font-size:13.5px;font-weight:800;margin-bottom:6px}
.pc .good h3{color:var(--sage)}
.pc .bad h3{color:var(--warn)}
.pc ul{list-style:none;font-size:14px}
.pc li{padding:5px 0 5px 18px;position:relative;border-bottom:1px dotted var(--line)}
.pc .good li::before{content:"+";position:absolute;left:2px;color:var(--sage);font-weight:800}
.pc .bad li::before{content:"−";position:absolute;left:2px;color:var(--warn);font-weight:800}
.lbl{font-size:12.5px;color:var(--muted);font-weight:700;margin-top:12px}
.cta{display:inline-block;margin-top:16px;font-size:13.5px;font-weight:700;padding:10px 20px;border:1.5px solid var(--ink);border-radius:3px;color:var(--ink);text-decoration:none}
.cta:hover{background:var(--ink);color:var(--card)}
.book{display:block;margin-top:16px;padding:14px 18px;border-radius:4px;background:var(--sage);color:#fff;font-size:15.5px;font-weight:800;text-align:center;text-decoration:none}
.book:hover{filter:brightness(1.08)}
.ad{font-size:12px;color:var(--muted);margin-top:6px;line-height:1.5}
.adbar{font-size:12px;color:var(--muted);background:var(--card);border:1px solid var(--line);border-radius:3px;padding:8px 12px;margin-bottom:12px;line-height:1.5}
.src{font-size:12px;color:var(--muted);margin-top:12px}

@media(prefers-color-scheme:dark){
  :root{
    --paper:#16181A; --card:#1F2225; --ink:#E9E7E1; --muted:#9CA29E;
    --line:#343A3C; --track:#4C5356; --sage:#84C0A8; --sage-lt:#23332E;
    --warn:#E79079; --warn-lt:#33221D; --tight:#DDB56C; --tight-lt:#2E2719;
  }
  .ph{background:linear-gradient(135deg,#2C3033,#23272A)}
  .blocked{color:#F0A88F}
  .extra,.note,.mini{color:#C3C9C5}
  .tip{color:#2A2E2B}
  .cta:hover{color:#16181A}
}
@media(max-width:520px){
  .facts,.pc{grid-template-columns:1fr}
  .head h1{font-size:clamp(22px,6.5vw,26px);letter-spacing:-.045em}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
"""

HEAD_COMMON = """<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">"""

# 첫 화면과 상세 페이지가 같이 쓰는 판정 (몸무게·체고는 브라우저에 저장해 둔다)
JUDGE_JS = """
function judge(el, w, h){
  const mw = el.dataset.w === "" ? null : parseFloat(el.dataset.w);
  const mh = el.dataset.h === "" ? null : parseFloat(el.dataset.h);
  const overW = mw !== null && w > mw;
  const overH = mh !== null && h > mh;
  if(overW || overH){
    const why = [];
    if(overW) why.push(`몸무게 ${mw}kg 이하만 받아요`);
    if(overH) why.push(`체고 ${mh}cm 이하만 받아요`);
    return {cls:"no", text: why.join(" · ")};
  }
  const tight = (mw !== null && w/mw > .85) || (mh !== null && h/mh > .85);
  if(tight) return {cls:"tight", text:"아슬아슬하게 통과해요"};
  if(mw === null && mh === null && el.dataset.free !== "1") return {cls:"tight", text:"크기 기준이 없어 확인이 필요해요"};
  return {cls:"ok", text:"갈 수 있어요"};
}
function loadDog(){
  try{ return JSON.parse(localStorage.getItem("kongi-dog") || "null"); }catch(_){ return null; }
}
function saveDog(w, h){
  try{ localStorage.setItem("kongi-dog", JSON.stringify({w, h})); }catch(_){}
}
"""


# ── 첫 화면 카드 ──────────────────────────────────────
def card(h):
    slug = h["slug"]
    href = page_link(f"hotels/{slug}/")
    ph = photos(h)
    if ph:
        img = f'<img class="thumb" src="{e(ph[0]["src"])}" alt="{e(h["name"])} 사진" loading="lazy">'
    else:
        img = '<div class="thumb ph">사진 준비 중</div>'
    f = facts(h)
    mini = []
    mini.append(f'마릿수 <b>{f["pets"] or "확인 필요"}</b>')
    mini.append(f'추가 요금 <b>{f["fee"] or "확인 필요"}</b>')
    pros = h.get("pros") or []
    return f"""
<article class="hotel" id="{e(slug)}" {data_wh(h)} data-free="{1 if h.get('weight_free') else ''}">
  {img}
  <div class="body">
    <div class="verdict"></div>
    <h2><a href="{e(href)}">{e(h.get("name"))}</a></h2>
    <p class="where">{e(place(h))}</p>
    <p class="limit">{e(limit_line(h))}</p>
    <p class="mini">{"".join(f"<span>{m}</span>" for m in mini)}</p>
    {f'<p class="extra">{e(pros[0])}</p>' if pros else ""}
    <span class="more">자세히 보기 →</span>
  </div>
</article>"""


OG_HOME_IMAGE = "img/maison-glad-jeju/1.jpg"  # 첫 화면 링크 미리보기 그림


def og_image(photos, src=None):
    """링크 미리보기 그림. 그림이 없으면 작은 카드로."""
    src = src or (photos[0]["src"] if photos else None)
    if not src:
        return '<meta name="twitter:card" content="summary">'
    return (f'<meta property="og:image" content="{SITE_URL}{e(src)}">\n'
            '<meta property="og:image:width" content="1448">\n'
            '<meta property="og:image:height" content="1086">\n'
            '<meta name="twitter:card" content="summary_large_image">')


def build_index(hotels, stamp):
    cards = "\n".join(card(h) for h in hotels)
    n = len(hotels)
    old = {str(h["old_id"]): page_link(f'hotels/{h["slug"]}/')
           for h in hotels if h.get("old_id")}
    ld = json_ld({"@context": "https://schema.org", "@type": "WebSite",
                  "name": "뽀시로그 스테이", "url": SITE_URL}) + "\n" + json_ld({
        "@context": "https://schema.org", "@type": "ItemList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": h["name"],
             "url": f'{SITE_URL}hotels/{h["slug"]}/'}
            for i, h in enumerate(hotels, 1)]})
    home_img = OG_HOME_IMAGE if os.path.exists(os.path.join(HERE, OG_HOME_IMAGE)) else None
    og_img = og_image([], home_img)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{HEAD_COMMON}
<title>우리 아이가 갈 수 있는 호텔 — 뽀시로그 스테이</title>
<meta name="description" content="호텔마다 다른 반려견 체중·체고 기준을 우리 아이 크기로 갈라서 보여드립니다. 숙소마다 규정과 장단점을 정리했어요.">
<meta property="og:site_name" content="뽀시로그 스테이">
<meta property="og:title" content="뽀시로그 스테이 | 우리 아이가 갈 수 있는 반려견 동반 호텔">
<meta property="og:description" content="우리 아이 크기를 넣으면 갈 수 있는 곳만 보여드려요.">
<meta property="og:url" content="{SITE_URL}">
{og_img}
<meta name="naver-site-verification" content="7bd89d186a0da12742775c8aa2707ae24a975a8f" />
<link rel="canonical" href="{SITE_URL}">
{ld}
<style>{CSS}</style>
</head>
<body>
<div class="wrap">

<header class="head">
  <p class="brand">뽀시로그 스테이</p>
  <h1>우리 아이가 갈 수 있는 호텔</h1>
  <p>호텔마다 받아주는 강아지 크기가 다릅니다. 우리 아이 몸무게와 키를 넣으면 갈 수 있는 곳을 위로 올려 드려요. 숙소를 누르면 규정과 장단점을 자세히 볼 수 있어요.</p>
</header>

<section class="panel">
  <div class="dials">
    <div class="dial">
      <label for="w">몸무게</label>
      <div class="v" id="wv">8<small>kg</small></div>
      <input type="range" id="w" min="1" max="45" step="0.5" value="8" aria-label="반려견 몸무게">
    </div>
    <div class="dial">
      <label for="h">체고 (바닥에서 어깨까지)</label>
      <div class="v" id="hv">32<small>cm</small></div>
      <input type="range" id="h" min="10" max="80" step="1" value="32" aria-label="반려견 체고">
    </div>
  </div>
  <p class="hint">↔ 손잡이를 좌우로 움직여 보세요. 넣은 크기는 상세 페이지에서도 그대로 쓰여요.</p>
  <p class="count" id="count"></p>
</section>

<main id="list">
{cards}
</main>
<button class="foldbtn" id="fold" hidden></button>

<p class="foot">
  반려동물 규정은 호텔이 예고 없이 바꿉니다. 예약 전에 호텔에 다시 확인해 주세요.
  숙소마다 확인한 날짜와 출처를 상세 페이지에 적어두었습니다.<br>
  {stamp} 갱신 · 숙소 {n}곳
</p>

</div>

<script>
{JUDGE_JS}
const OLD = {json.dumps(old)};
if(/^#h\\d+$/.test(location.hash) && OLD[location.hash.slice(2)]){{
  location.replace(OLD[location.hash.slice(2)]);
}}

const list = document.getElementById("list");
const cards = [...list.querySelectorAll(".hotel")];
const fold = document.getElementById("fold");
const ws = document.getElementById("w"), hs = document.getElementById("h");
let opened = false;

function paint(blocked){{
  blocked.forEach(c => c.classList.toggle("hide", !opened));
  if(blocked.length === 0){{ fold.hidden = true; return; }}
  fold.hidden = false;
  fold.textContent = opened ? "조건이 안 맞는 곳 접기" : `조건이 안 맞는 곳 ${{blocked.length}}군데 보기`;
}}
fold.addEventListener("click", () => {{
  opened = !opened;
  paint(cards.filter(c => c.classList.contains("no")));
}});

function apply(){{
  const w = parseFloat(ws.value), h = parseInt(hs.value, 10);
  document.getElementById("wv").innerHTML = w + "<small>kg</small>";
  document.getElementById("hv").innerHTML = h + "<small>cm</small>";
  saveDog(w, h);
  let pass = 0;
  cards.forEach(c => {{
    const r = judge(c, w, h);
    c.classList.toggle("no", r.cls === "no");
    const v = c.querySelector(".verdict");
    v.className = "verdict " + r.cls;
    v.textContent = r.text;
    if(r.cls !== "no") pass++;
  }});
  const ok = cards.filter(c => !c.classList.contains("no"));
  const blocked = cards.filter(c => c.classList.contains("no"));
  [...ok, ...blocked].forEach(c => list.appendChild(c));
  if(ok.length === 0) opened = true;
  paint(blocked);
  document.getElementById("count").innerHTML = pass
    ? `${{w}}kg · ${{h}}cm 라면 <b>${{pass}}곳</b> 갈 수 있어요`
    : `${{w}}kg · ${{h}}cm 를 받아주는 곳이 아직 없어요`;
}}
ws.addEventListener("input", apply);
hs.addEventListener("input", apply);

const q = new URLSearchParams(location.search);
const saved = loadDog();
const qw = parseFloat(q.get("w")), qh = parseFloat(q.get("h"));
if(qw > 0) ws.value = Math.min(Math.max(qw, 1), 45); else if(saved) ws.value = saved.w;
if(qh > 0) hs.value = Math.min(Math.max(qh, 10), 80); else if(saved) hs.value = saved.h;
apply();
</script>
{hit_js('home')}
</body>
</html>
"""


# ── 숙소 상세 페이지 ──────────────────────────────────
def detail(h, stamp):
    slug = h["slug"]
    name = h.get("name") or ""
    f = facts(h)
    back = page_link("../../")
    ph = photos(h, "../../")
    def fig(i):
        """그림 한 장. 첫 장은 맨 위, 나머지는 섹션 사이에 한 장씩 놓는다."""
        if i >= len(ph):
            return ""
        p = ph[i]
        cap = f'<figcaption>{e(p["credit"])}</figcaption>' if p.get("credit") else ""
        return (f'<figure class="pic"><img src="{e(p["src"])}" '
                f'alt="{e(p.get("alt") or name + " 사진")}" loading="{"eager" if i == 0 else "lazy"}">'
                f'{cap}</figure>')

    if ph:
        gal = fig(0)
    else:
        gal = ('<div class="pic ph">사진 준비 중'
               '<small>호텔에 사용 허락을 받은 사진을 올릴 예정이에요</small></div>')
    # 섹션 사이에 놓을 자리 3곳 (장단점 뒤, 규정 뒤, 객실과 시설 뒤). 남는 그림은 맨 끝에
    has_room = bool(h.get("amenity") or h.get("facility"))
    slots = [fig(1), fig(2), fig(3) if has_room else ""]
    rest = "".join(fig(i) for i in range(4 if has_room else 3, len(ph)))

    pros, cons = h.get("pros") or [], h.get("cons") or []
    pc = ""
    if pros or cons:
        pc = f"""
<section class="sec">
  <h2>한눈에 보는 장단점</h2>
  <div class="pc">
    <div class="good"><h3>좋은 점</h3><ul>{"".join(f"<li>{e(x)}</li>" for x in pros) or "<li>정리 중</li>"}</ul></div>
    <div class="bad"><h3>아쉬운 점</h3><ul>{"".join(f"<li>{e(x)}</li>" for x in cons) or "<li>정리 중</li>"}</ul></div>
  </div>
</section>"""

    notes = "".join(f'<p class="note">{e(p.strip())}</p>'
                    for p in str(h.get("note") or "").split("\n") if p.strip())
    src = h.get("source_url")
    label = h.get("source_label") or "호텔 공식 반려견 규정"
    src_html = (f'<a href="{e(src)}" target="_blank" rel="noopener nofollow">{e(label)}</a>'
                if src else e(label))
    checked = f' · {e(h["checked_on"])} 확인' if h.get("checked_on") else ""
    cta = (f'<a class="cta" href="{e(src)}" target="_blank" rel="noopener nofollow">호텔 공식 안내 보기</a>'
           if src else "")

    # 네이버 여행 커넥트 예약 링크 (hotels.json 의 booking_url). 수수료 고지는 버튼 바로 아래 글자로 둔다.
    bu = str(h.get("booking_url") or "").strip()
    book = ""
    if bu.startswith("https://"):
        book = (f'<a class="book" href="{e(bu)}" target="_blank" rel="sponsored noopener nofollow">네이버에서 최저가 비교하기</a>'
                )
    adbar = f'<p class="adbar">{AD_TEXT}</p>' if book else ""

    desc = f'{name} 반려견 동반 규정: {limit_line(h)}, 추가 요금 {f["fee"] or "확인 필요"}. 장단점과 준비물을 정리했어요.'
    ld = json_ld({
        "@context": "https://schema.org", "@type": "Hotel", "name": name,
        "url": f"{SITE_URL}hotels/{slug}/", "petsAllowed": True,
        "address": {"@type": "PostalAddress", "addressRegion": h.get("region") or "",
                    "addressLocality": h.get("city") or "", "addressCountry": "KR"},
    })

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
{HEAD_COMMON}
<title>{e(name)} 반려견 동반 규정과 장단점 — 뽀시로그 스테이</title>
<meta name="description" content="{e(desc)}">
<meta property="og:site_name" content="뽀시로그 스테이">
<meta property="og:title" content="{e(name)} 반려견 동반 규정 | 뽀시로그 스테이">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE_URL}hotels/{slug}/">
{og_image(h.get("photos") or [])}
<link rel="canonical" href="{SITE_URL}hotels/{slug}/">
{ld}
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
{adbar}
<a class="back" href="{e(back)}">← 뽀시로그 스테이 숙소 목록</a>

{gal}

<header class="title" id="me" {data_wh(h)} data-free="{1 if h.get('weight_free') else ''}">
  <p class="where">{e(place(h))}</p>
  <h1>{e(name)}</h1>
  <p class="limit">{e(limit_line(h))}</p>
  <p class="mine" id="mine" hidden></p>
  {book}
</header>
{pc}
{slots[0]}
<section class="sec">
  <h2>반려견 규정</h2>
  <div class="facts">
    {fact("같이 갈 수 있는 마릿수", f["pets"])}
    {fact("추가 요금", f["fee"])}
    {fact("보증금", f["dep"])}
    {fact("접종 증명", f["vac"])}
    {fact("로비·식당 동반", f["com"])}
    {fact("미리 예약", f["adv"])}
  </div>
  {f'<p class="blocked"><b>받지 않는 경우</b> — {e(h["breed_blocked"])}</p>' if h.get("breed_blocked") else ""}
  {f'<span class="tip">{e(h["tip"])}</span>' if h.get("tip") else ""}
  {notes}
</section>
{slots[1]}

{f'''<section class="sec">
  <h2>객실과 시설</h2>
  {f'<p class="lbl">준비된 용품</p><p class="extra">{e(h["amenity"])}</p>' if h.get("amenity") else ""}
  {f'<p class="lbl">객실·시설</p><p class="extra">{e(h["facility"])}</p>' if h.get("facility") else ""}
</section>''' if h.get("amenity") or h.get("facility") else ""}
{slots[2]}{rest}

<section class="sec">
  <h2>예약 전에</h2>
  <p class="note">반려동물 규정은 호텔이 예고 없이 바꿉니다. 예약 전에 호텔에 한 번 더 확인해 주세요.</p>
  {book}
  {cta}
  <p class="src">출처: {src_html}{checked}</p>
</section>

<p class="foot">{stamp} 갱신 · <a href="{e(back)}">다른 숙소 보기</a></p>
</div>
<script>
{JUDGE_JS}
const dog = loadDog();
const box = document.getElementById("mine");
if(dog){{
  const r = judge(document.getElementById("me"), dog.w, dog.h);
  box.hidden = false;
  box.className = "mine " + r.cls;
  box.innerHTML = `우리 아이 ${{dog.w}}kg · ${{dog.h}}cm 기준: ${{r.text}} <a href="{e(back)}">크기 바꾸기</a>`;
}}
</script>
{hit_js('hotel')}
</body>
</html>
"""


def sitemap(hotels):
    urls = [SITE_URL] + [f'{SITE_URL}hotels/{h["slug"]}/' for h in hotels]
    body = "\n".join(f"  <url>\n    <loc>{u}</loc>\n  </url>" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{body}\n</urlset>\n")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    with open(os.path.join(HERE, "hotels.json"), encoding="utf-8") as f:
        hotels = json.load(f).get("hotels", [])
    print(f"숙소 {len(hotels)}곳을 읽었습니다.")
    if not hotels:
        sys.exit("hotels.json 에 숙소가 없습니다.")

    seen = set()
    for h in hotels:
        s = h.get("slug") or ""
        if not s or not all(c.isascii() and (c.isalnum() or c == "-") for c in s) or s != s.lower():
            sys.exit(f'slug 가 없거나 잘못됐습니다: {h.get("name")} ({s!r}) — 영어 소문자·숫자·- 만 쓰세요.')
        if s in seen:
            sys.exit(f"slug 가 겹칩니다: {s}")
        seen.add(s)

    stamp = datetime.now(KST).strftime("%Y-%m-%d")

    # 지난번에 만든 상세 페이지를 지우고 새로 굽는다 (빠진 숙소의 페이지가 남지 않게)
    out_dir = os.path.join(HERE, "hotels")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)

    write(os.path.join(HERE, "index.html"), build_index(hotels, stamp))
    for h in hotels:
        write(os.path.join(out_dir, h["slug"], "index.html"), detail(h, stamp))
    write(os.path.join(HERE, "sitemap.xml"), sitemap(hotels))
    print(f"만들었습니다: index.html, 상세 페이지 {len(hotels)}개, sitemap.xml")


if __name__ == "__main__":
    main()
