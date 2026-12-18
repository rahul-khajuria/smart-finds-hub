#!/usr/bin/env python3
"""Local-first multi-merchant Smart Finds Hub workspace."""
import csv, hashlib, io, json, os, re, sqlite3, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from smartfinds.agent import parse_instruction, process_candidates

ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get("SMART_FINDS_DB", ROOT/"data"/"smart_finds.sqlite3"))
HOST=os.environ.get("SMART_FINDS_HOST","127.0.0.1")
PORT=int(os.environ.get("SMART_FINDS_PORT","8787"))
GENERIC_DISCLOSURE="Affiliate link: I may earn a commission if you buy through this link, at no extra cost to you."
NETWORKS={"amazon":"Amazon Associates","meesho":"Meesho Affiliate","flipkart":"Flipkart Affiliate","none":"No affiliate link"}
MERCHANTS={"amazon","meesho","flipkart","other"}

def stamp(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def dbopen():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB); db.row_factory=sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS products(
      id TEXT PRIMARY KEY,title TEXT NOT NULL,amazon_url TEXT NOT NULL,
      affiliate_url TEXT NOT NULL,image_url TEXT NOT NULL,category TEXT DEFAULT '',
      notes TEXT DEFAULT '',source TEXT DEFAULT 'manual',status TEXT DEFAULT 'draft',
      content_json TEXT DEFAULT '{}',created_at TEXT NOT NULL,updated_at TEXT NOT NULL)""")
    cols={r["name"] for r in db.execute("PRAGMA table_info(products)")}
    for name,ddl in [
      ("merchant","TEXT NOT NULL DEFAULT 'amazon'"),
      ("product_url","TEXT NOT NULL DEFAULT ''"),
      ("affiliate_network","TEXT NOT NULL DEFAULT 'amazon'"),
    ]:
        if name not in cols: db.execute("ALTER TABLE products ADD COLUMN "+name+" "+ddl)
    db.execute("UPDATE products SET product_url=amazon_url WHERE product_url=''")
    db.execute("""CREATE TABLE IF NOT EXISTS scheduled_posts (
      id TEXT PRIMARY KEY, product_id TEXT NOT NULL, platform TEXT NOT NULL, scheduled_at TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'scheduled', attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT DEFAULT '',
      created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
      FOREIGN KEY(product_id) REFERENCES products(id))""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_scheduled_due ON scheduled_posts(status,scheduled_at)")
    db.execute("""CREATE TABLE IF NOT EXISTS affiliate_report_rows (
      id TEXT PRIMARY KEY, import_key TEXT NOT NULL UNIQUE, merchant TEXT NOT NULL,
      product_id TEXT, report_date TEXT NOT NULL, clicks INTEGER NOT NULL DEFAULT 0,
      orders INTEGER NOT NULL DEFAULT 0, commission_inr REAL NOT NULL DEFAULT 0,
      imported_at TEXT NOT NULL,
      FOREIGN KEY(product_id) REFERENCES products(id))""")
    db.execute("""CREATE TABLE IF NOT EXISTS instagram_reels (
      media_id TEXT PRIMARY KEY, product_id TEXT NOT NULL, keyword TEXT NOT NULL DEFAULT 'link',
      status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL,
      FOREIGN KEY(product_id) REFERENCES products(id))""")
    db.commit(); return db

def url(value,label,required=True):
    value=(value or "").strip()
    if not value and not required: return ""
    p=urlparse(value)
    if p.scheme not in ("http","https") or not p.netloc: raise ValueError(label+" must be a valid http(s) URL.")
    return value

def clean(p):
    title=str(p.get("title","")).strip()
    if not title: raise ValueError("Product title is required.")
    merchant=str(p.get("merchant") or "amazon").lower().strip()
    if merchant not in MERCHANTS: raise ValueError("Merchant must be Amazon, Meesho, Flipkart, or Other.")
    product_url=url(p.get("product_url") or p.get("amazon_url"),"Product URL")
    network=str(p.get("affiliate_network") or ("amazon" if merchant=="amazon" else "meesho" if merchant=="meesho" else "flipkart" if merchant=="flipkart" else "none")).lower()
    if network not in NETWORKS: raise ValueError("Unsupported affiliate network.")
    expected_network={"amazon":"amazon","meesho":"meesho","flipkart":"flipkart"}.get(merchant)
    if expected_network and network not in (expected_network,"none"):
        raise ValueError("Affiliate network must match the selected merchant, or choose No affiliate link.")
    affiliate_url=url(p.get("affiliate_url"),"Affiliate URL",required=False)
    if network!="none" and not affiliate_url: raise ValueError("Add your generated affiliate URL or select No affiliate link.")
    if network=="none": affiliate_url=""
    return dict(title=title[:180],merchant=merchant,product_url=product_url,
      amazon_url=product_url if merchant=="amazon" else "",
      affiliate_network=network,affiliate_url=affiliate_url,
      image_url=url(p.get("image_url"),"Image URL"),
      category=str(p.get("category","")).strip()[:80],
      notes=str(p.get("notes","")).strip()[:2000])

def draft(p):
    category=p.get("category") or "Everyday Finds"
    title=p["title"]
    base=("A find to explore in "+category.lower()+": "+title+". "
          "Check the product listing for current specifications, price, availability, and seller details.")
    if p.get("notes"): base+="\n\nDetails to verify: "+p["notes"]
    disclosure=(("As an Amazon Associate I earn from qualifying purchases. #ad" if p.get("affiliate_network")=="amazon" else "This post contains a Flipkart affiliate link. I may earn a commission from qualifying purchases. #ad" if p.get("affiliate_network")=="flipkart" else GENERIC_DISCLOSURE) if p.get("affiliate_url") else "No affiliate link added yet. Add and verify one before sharing.")
    caption=base+"\n\n"+disclosure
    tags=["#SmartFindsHub","#"+re.sub(r"[^A-Za-z0-9]","",category.title())+"Finds"]
    return {
      "social":{"instagram":{"caption":caption+"\n\n"+" ".join(tags),"format":"Reel or feed caption"},
                "facebook":{"caption":caption,"format":"Page post"},
                "pinterest":{"title":title[:100],"description":caption[:800],"format":"Pin"}},
      "hashtags":tags,"disclosure":disclosure,
      "review_note":"Verify product facts, image rights, affiliate URL, and current price before approval. Do not claim personal use or guaranteed results.",
      "publishing_blocked":not bool(p.get("affiliate_url")),
      "generated_at":stamp()
    }

def item(row):
    x=dict(row); x["content"]=json.loads(x.pop("content_json") or "{}"); return x

class Handler(BaseHTTPRequestHandler):
    def sendj(self,obj,status=200):
        b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(b)))
        self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(b)
    def body(self):
        n=int(self.headers.get("Content-Length","0"))
        if n>1000000: raise ValueError("Request too large.")
        return json.loads(self.rfile.read(n) or b"{}")
    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/":
            f=ROOT/"web"/"index.html"
            if not f.exists(): return self.sendj({"error":"Dashboard missing"},404)
            b=f.read_bytes(); self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
        if path=="/health": return self.sendj({"ok":True,"mode":"local","merchants":sorted(MERCHANTS),"social_channels":["instagram","facebook","pinterest"]})
        if path=="/api/agent/status":
            with dbopen() as d:
                total=d.execute("SELECT COUNT(*) FROM products").fetchone()[0]
                ready=d.execute("SELECT COUNT(*) FROM products WHERE affiliate_url != \"\"").fetchone()[0]
                published=d.execute("SELECT COUNT(*) FROM products WHERE status = \"published\"").fetchone()[0]
            return self.sendj({"products":total,"affiliate_ready":ready,"published":published,"paid_services_allowed":False,"publishing_enabled":False,"video_mode":"local_ffmpeg_espeak"})
        if path=="/api/products":
            with dbopen() as d: rows=d.execute("SELECT * FROM products ORDER BY created_at DESC").fetchall()
            return self.sendj({"products":[item(r) for r in rows]})
        if path=="/api/scheduled":
            with dbopen() as d:
                rows=d.execute("""SELECT s.*,p.title,p.merchant,p.affiliate_url FROM scheduled_posts s JOIN products p ON p.id=s.product_id ORDER BY s.scheduled_at""").fetchall()
            return self.sendj({"scheduled":[dict(r) for r in rows]})
        if path=="/api/analytics/summary":
            with dbopen() as d:
                products=d.execute("SELECT COUNT(*) FROM products").fetchone()[0]
                ready=d.execute("SELECT COUNT(*) FROM products WHERE affiliate_url != ''").fetchone()[0]
                statuses=[dict(r) for r in d.execute("SELECT status,COUNT(*) AS count FROM products GROUP BY status").fetchall()]
                queue=[dict(r) for r in d.execute("SELECT status,COUNT(*) AS count FROM scheduled_posts GROUP BY status").fetchall()]
                totals=dict(d.execute("SELECT COALESCE(SUM(clicks),0) clicks,COALESCE(SUM(orders),0) orders,COALESCE(SUM(commission_inr),0) commission_inr FROM affiliate_report_rows").fetchone())
                merchant_totals=[dict(r) for r in d.execute("SELECT merchant,SUM(clicks) clicks,SUM(orders) orders,SUM(commission_inr) commission_inr FROM affiliate_report_rows GROUP BY merchant").fetchall()]
            return self.sendj({"products":products,"affiliate_ready":ready,"product_statuses":statuses,"schedule_statuses":queue,"affiliate_totals":totals,"merchant_totals":merchant_totals,"note":"Totals reflect only rows imported from your official affiliate reports. Clicks are not conversions."})
        if path=="/api/instagram/reels":
            with dbopen() as d:
                rows=d.execute("""SELECT r.media_id,r.product_id,r.keyword,r.status,r.created_at,p.title,p.affiliate_url
                  FROM instagram_reels r JOIN products p ON p.id=r.product_id ORDER BY r.created_at DESC""").fetchall()
            return self.sendj({"reels":[dict(r) for r in rows]})
        m=re.fullmatch(r"/api/products/([0-9a-f-]+)",path)
        if m:
            with dbopen() as d: row=d.execute("SELECT * FROM products WHERE id=?",(m.group(1),)).fetchone()
            return self.sendj({"product":item(row)} if row else {"error":"Not found"},200 if row else 404)
        return self.sendj({"error":"Not found"},404)
    def do_POST(self):
        path=urlparse(self.path).path
        try:
            if path=="/api/agent/plan":
                plan=parse_instruction(self.body().get("prompt",""))
                with dbopen() as d:
                    plan["catalog_products"]=d.execute("SELECT COUNT(*) FROM products").fetchone()[0]
                    plan["already_used_products"]=d.execute("SELECT COUNT(*) FROM products WHERE status IN (\"approved\",\"published\",\"archived\")").fetchone()[0]
                return self.sendj({"plan":plan})
            if path=="/api/agent/claude-prompt":
                data=self.body(); instruction=str(data.get("prompt","")).strip()
                if not instruction: raise ValueError("Enter a product research instruction first.")
                with dbopen() as d:
                    existing=[dict(r) for r in d.execute("SELECT title,merchant,product_url FROM products").fetchall()]
                prompt = (
                    "You are helping prepare a compliant affiliate product research batch for Smart Finds Hub in India. "
                    "Use only sources and product data the user is authorized to access; do not scrape marketplaces or bypass access controls. "
                    "Never invent prices, discounts, ratings, stock, sales, reviews, specifications, or affiliate URLs. "
                    "Do not create affiliate links. Return only candidate products with verifiable source URLs and publicly usable image URLs, "
                    "and cite the source for each factual field. If a field cannot be verified, leave it blank. "
                    "Avoid all existing products below by normalized product URL and title.\\n\\n"
                    "USER REQUEST:\\n" + instruction + "\\n\\n"
                    "EXISTING CATALOG (deduplicate against these):\\n" + json.dumps(existing,ensure_ascii=False) +
                    "\\n\\nOUTPUT: Return CSV with exactly these headers: title,product_url,merchant,affiliate_network,affiliate_url,image_url,category,notes. "
                    "Use merchant amazon/meesho/flipkart/other. Set affiliate_network=none and affiliate_url blank unless the user supplied a valid affiliate URL. "
                    "Do not invent image URLs. Include a source URL in notes. Keep products relevant to India. "
                    "The user will verify each row and paste their own affiliate link before approval."
                )
                return self.sendj({"prompt":prompt,"mode":"Claude Pro manual handoff","api_key_required":False,"paid_api_calls":False})
            if path=="/api/agent/candidates":
                data=self.body()
                result=process_candidates(DB,data.get("candidates",[]),data.get("limit",100))
                return self.sendj(result,201)
            if path=="/api/analytics/import-csv":
                raw=str(self.body().get("csv",""))
                reader=csv.DictReader(io.StringIO(raw))
                required={"merchant","report_date","clicks","orders","commission_inr"}
                if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
                    raise ValueError("Required CSV headers: merchant, report_date, clicks, orders, commission_inr. Optional: product_url.")
                imported=0; skipped=0; errors=[]
                with dbopen() as d:
                    for line,row in enumerate(reader,2):
                        try:
                            merchant=str(row.get("merchant","")).strip().lower()
                            if merchant not in ("amazon","meesho","flipkart"): raise ValueError("Unsupported merchant.")
                            day=str(row.get("report_date","")).strip()
                            datetime.fromisoformat(day)
                            clicks=int(row.get("clicks") or 0); orders=int(row.get("orders") or 0); commission=float(row.get("commission_inr") or 0)
                            if min(clicks,orders,commission)<0: raise ValueError("Metrics cannot be negative.")
                            product_id=None
                            product_url_value=str(row.get("product_url","")).strip()
                            if product_url_value:
                                match=d.execute("SELECT id,merchant FROM products WHERE product_url=?",(product_url_value,)).fetchone()
                                if not match: raise ValueError("product_url does not match a catalog item.")
                                if match["merchant"]!=merchant: raise ValueError("Report merchant does not match catalog merchant.")
                                product_id=match["id"]
                            canonical="|".join([merchant,day,str(clicks),str(orders),str(commission),product_url_value])
                            key=hashlib.sha256(canonical.encode()).hexdigest()
                            cur=d.execute("""INSERT OR IGNORE INTO affiliate_report_rows
                              (id,import_key,merchant,product_id,report_date,clicks,orders,commission_inr,imported_at)
                              VALUES(?,?,?,?,?,?,?,?,?)""",(str(uuid.uuid4()),key,merchant,product_id,day,clicks,orders,commission,stamp()))
                            if cur.rowcount: imported+=1
                            else: skipped+=1
                        except Exception as exc: errors.append({"line":line,"error":str(exc)})
                return self.sendj({"imported":imported,"skipped_duplicates":skipped,"errors":errors})
            if path=="/api/scheduled":
                data=self.body(); product_id=str(data.get("product_id","")); platform=str(data.get("platform","")).lower(); when=str(data.get("scheduled_at","")).strip()
                if platform not in ("instagram","facebook","pinterest"): raise ValueError("Choose Instagram, Facebook, or Pinterest.")
                try: due=datetime.fromisoformat(when.replace("Z","+00:00"))
                except Exception: raise ValueError("scheduled_at must be an ISO-8601 date/time with timezone.")
                if due.tzinfo is None: raise ValueError("Schedule time must include a timezone offset.")
                with dbopen() as d:
                    row=d.execute("SELECT status,affiliate_url,content_json FROM products WHERE id=?",(product_id,)).fetchone()
                    if not row: raise ValueError("Product not found.")
                    if not row["affiliate_url"]: raise ValueError("Add a verified affiliate URL before scheduling.")
                    if row["status"] != "approved": raise ValueError("Approve the product content before scheduling.")
                    content=json.loads(row["content_json"] or "{}")
                    if content.get("publishing_blocked"): raise ValueError("Content is blocked from publishing.")
                    sid=str(uuid.uuid4()); now=stamp()
                    d.execute("INSERT INTO scheduled_posts(id,product_id,platform,scheduled_at,status,attempts,last_error,created_at,updated_at) VALUES(?,?,?,?, 'scheduled',0,'',?,?)",(sid,product_id,platform,due.astimezone(timezone.utc).isoformat(),now,now))
                return self.sendj({"id":sid,"status":"scheduled","message":"Queued locally. The worker will only mark it ready; publishing remains disabled."},201)
            if path=="/api/products":
                p=clean(self.body()); pid=str(uuid.uuid4()); t=stamp()
                with dbopen() as d:
                    d.execute("""INSERT INTO products(id,title,amazon_url,affiliate_url,image_url,category,notes,source,status,content_json,created_at,updated_at,merchant,product_url,affiliate_network)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(pid,p["title"],p["amazon_url"],p["affiliate_url"],p["image_url"],p["category"],p["notes"],"manual","draft","{}",t,t,p["merchant"],p["product_url"],p["affiliate_network"]))
                return self.sendj({"id":pid,"message":"Saved"},201)
            if path=="/api/instagram/reels":
                data=self.body()
                media_id=str(data.get("media_id","")).strip()
                product_id=str(data.get("product_id","")).strip()
                keyword=str(data.get("keyword","link")).strip().lower()
                if not media_id or not re.fullmatch(r"[0-9A-Za-z_]+",media_id):
                    raise ValueError("Enter the published Instagram media/Reel ID.")
                if not keyword or len(keyword)>32 or not re.fullmatch(r"[a-z0-9_-]+",keyword):
                    raise ValueError("Keyword must contain 1-32 letters, numbers, hyphens, or underscores.")
                with dbopen() as d:
                    product=d.execute("SELECT id,merchant,affiliate_network,affiliate_url,status FROM products WHERE id=?",(product_id,)).fetchone()
                    if not product: raise ValueError("Select an existing product.")
                    if product["merchant"]!="meesho" or product["affiliate_network"]!="meesho":
                        raise ValueError("This Reel automation is currently Meesho-only.")
                    if not product["affiliate_url"]: raise ValueError("Product needs a Meesho affiliate URL.")
                    d.execute("""INSERT INTO instagram_reels(media_id,product_id,keyword,status,created_at)
                      VALUES(?,?,?,'active',?) ON CONFLICT(media_id) DO UPDATE SET
                      product_id=excluded.product_id,keyword=excluded.keyword,status='active'""",
                      (media_id,product_id,keyword,stamp()))
                return self.sendj({"message":"Reel connected to Meesho product.","media_id":media_id},201)
            if path=="/api/import/csv":
                reader=csv.DictReader(io.StringIO(str(self.body().get("csv",""))))
                if not reader.fieldnames or not {"title","product_url","image_url"}.issubset(reader.fieldnames):
                    raise ValueError("CSV headers required: title, product_url, image_url. Optional: merchant, affiliate_network, affiliate_url, category, notes. Legacy amazon_url is also accepted.")
                added=0; errors=[]
                with dbopen() as d:
                    for line,row in enumerate(reader,2):
                        try:
                            if not row.get("product_url"): row["product_url"]=row.get("amazon_url","")
                            p=clean(row); pid=str(uuid.uuid4()); t=stamp()
                            d.execute("""INSERT INTO products(id,title,amazon_url,affiliate_url,image_url,category,notes,source,status,content_json,created_at,updated_at,merchant,product_url,affiliate_network)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(pid,p["title"],p["amazon_url"],p["affiliate_url"],p["image_url"],p["category"],p["notes"],"csv","candidate","{}",t,t,p["merchant"],p["product_url"],p["affiliate_network"]))
                            added+=1
                        except Exception as e: errors.append({"line":line,"error":str(e)})
                return self.sendj({"imported":added,"errors":errors})
            m=re.fullmatch(r"/api/products/([0-9a-f-]+)/draft",path)
            if m:
                with dbopen() as d:
                    row=d.execute("SELECT * FROM products WHERE id=?",(m.group(1),)).fetchone()
                    if not row: return self.sendj({"error":"Not found"},404)
                    p=dict(row); c=draft(p); d.execute("UPDATE products SET content_json=?,status='review',updated_at=? WHERE id=?",(json.dumps(c,ensure_ascii=False),stamp(),m.group(1)))
                return self.sendj({"content":c,"status":"review"})
        except (ValueError,json.JSONDecodeError) as e: return self.sendj({"error":str(e)},400)
        except Exception as e: return self.sendj({"error":"Server error: "+str(e)},500)
        return self.sendj({"error":"Not found"},404)
    def do_PATCH(self):
        cancel=re.fullmatch(r"/api/scheduled/([0-9a-f-]+)/cancel",urlparse(self.path).path)
        if cancel:
            with dbopen() as d:
                cur=d.execute("UPDATE scheduled_posts SET status='cancelled',updated_at=? WHERE id=? AND status='scheduled'",(stamp(),cancel.group(1)))
            return self.sendj({"cancelled":cur.rowcount==1},200 if cur.rowcount else 409)
        m=re.fullmatch(r"/api/products/([0-9a-f-]+)/status",urlparse(self.path).path)
        if not m: return self.sendj({"error":"Not found"},404)
        try:
            s=str(self.body().get("status",""))
            if s not in ("draft","candidate","review","approved","archived"): raise ValueError("Invalid status.")
            with dbopen() as d:
                row=d.execute("SELECT affiliate_url,content_json FROM products WHERE id=?",(m.group(1),)).fetchone()
                if not row: return self.sendj({"error":"Not found"},404)
                if s=="approved" and not row["affiliate_url"]: raise ValueError("Cannot approve: add a verified affiliate URL first.")
                cur=d.execute("UPDATE products SET status=?,updated_at=? WHERE id=?",(s,stamp(),m.group(1)))
            return self.sendj({"status":s})
        except ValueError as e: return self.sendj({"error":str(e)},400)
    def log_message(self,fmt,*args): print(stamp(),fmt%args)

if __name__=="__main__":
    dbopen().close()
    print("Smart Finds Hub: http://"+HOST+":"+str(PORT))
    print("Local-only by default. Do not expose this server directly to the internet.")
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
