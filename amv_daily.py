# -*- coding: utf-8 -*-
"""每天盘后抓取全市场日线，按逐股活筹池公式计算 0AMV，输出 amv.json。

数据源（无需登录、无需 akshare）：
- 新浪 KLineData：收盘价、成交量（股），近 300 个交易日
- 腾讯行情快照：流通市值（用于换算流通股本）

GitHub Actions 每天 16:30（北京时间）运行。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import re
import time
from datetime import date, timedelta

import numpy as np
import pandas as pd
import requests

START = "20251201"
OUT = "amv.json"
UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"}


def load_codes():
    codes = [x.strip() for x in open("codes.txt", encoding="utf-8") if x.strip()]
    if not codes:
        raise SystemExit("codes.txt missing")
    return codes


def get_shares(codes):
    """腾讯快照：字段 3=价格，44=流通市值(亿) → 流通股本。"""
    out = {}
    for i in range(0, len(codes), 250):
        chunk = codes[i:i + 250]
        try:
            r = requests.get("https://qt.gtimg.cn/q=" + ",".join(chunk), headers=UA, timeout=20)
            r.encoding = "gbk"
            for line in r.text.split(";"):
                if "~" not in line:
                    continue
                f = line.split("~")
                if len(f) < 45:
                    continue
                sym = f[2]
                try:
                    price = float(f[3]); mv = float(f[44])
                except ValueError:
                    continue
                if price > 0 and mv > 0:
                    out[("sh" if sym.startswith(("6", "9")) or sym.startswith("68") else "sz") + sym] = mv * 1e8 / price
        except Exception as e:
            print("quote chunk failed", i, e, flush=True)
    return out


def one(sym):
    for k in range(3):
        try:
            u = ("https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/"
                 f"CN_MarketDataService.getKLineData?symbol={sym}&scale=240&ma=no&datalen=300")
            r = requests.get(u, headers=UA, timeout=20)
            m = re.search(r"\((\[.*\])\)", r.text, re.S)
            if not m:
                continue
            rows = json.loads(m.group(1))
            if not rows:
                continue
            out = []
            for x in rows:
                d = x["day"][:10]
                if d < "2025-12-01":
                    continue
                out.append((d, float(x["close"]), float(x["volume"])))
            return sym, out
        except Exception:
            time.sleep(1 + k)
    return sym, None


def compute(panel, shares):
    panel["date"] = pd.to_datetime(panel["date"])
    close = panel.pivot_table(index="date", columns="code", values="close", aggfunc="last").sort_index().ffill()
    vol = panel.pivot_table(index="date", columns="code", values="volume", aggfunc="last").sort_index()
    sh = pd.Series(shares).reindex(close.columns)
    q = vol.div(sh, axis=1).clip(0, 1)
    dates = close.index
    T, N = close.shape
    init = q.iloc[:32].median(axis=0).fillna(0).values
    f = init.astype(float)
    last_v = np.zeros(N)
    out = []
    for i in range(T):
        qi = q.iloc[i].values
        has = ~np.isnan(qi)
        fn = np.where(has, qi + (12 / 13) * (1 - qi) * f, f)
        v = close.iloc[i].values * sh.values * fn
        v = np.where(np.isnan(v), last_v, v)
        last_v = v
        f = fn
        out.append((dates[i], float(np.nansum(v))))
    return pd.Series(dict(out)).sort_index()


def main():
    codes = load_codes()
    shares = get_shares(codes)
    print("codes", len(codes), "shares", len(shares), flush=True)
    rows = []
    t = time.time()
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        for i, (sym, data) in enumerate(ex.map(one, codes)):
            if data:
                for d, c, v in data:
                    rows.append((d, sym, c, v))
            if i % 500 == 0:
                print(i, "done", round(time.time() - t, 1), "s", flush=True)
    panel = pd.DataFrame(rows, columns=["date", "code", "close", "volume"])
    amv = compute(panel, shares)
    vals = amv.tail(40)
    out = {
        "updated": str(vals.index[-1].date()),
        "source": "self-computed active-chip pool (Sina close/volume + Tencent float shares)",
        "unit_note": "v 为原始人民币数值；MA10 比较请用 v 本身",
        "values": [{"date": str(d.date()), "v": float(v)} for d, v in vals.items()],
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("saved", OUT, out["updated"], len(vals), flush=True)


if __name__ == "__main__":
    main()
