"""Run from project root after fetch_releases.py. No network needed for cleaning."""
from pathlib import Path
import numpy as np
import pandas as pd

out = Path("clean")
def save(df, name):
    df.to_csv(out / (name+".csv"), index=False, encoding="utf-8-sig",date_format="%Y-%m-%d")

raw = pd.read_excel("NVDA_2022_2026.xlsx")
raw.columns = ["date","open","high","low","close","adj_close","volume"]
event = raw.open.astype(str).str.contains("Dividend|Stock Splits")
events = raw.loc[event,["date","open"]].rename(columns={"open":"description"}).sort_values("date")
save(events,"corporate_actions")
p = raw.loc[~event].set_index("date").apply(pd.to_numeric).sort_index()
assert p.index.is_unique and p.index.notna().all() and (p.index.dayofweek<5).all()
assert events.date.isin(p.index).all() and np.isfinite(p).all().all() and (p>0).all().all()
assert (p.low<=p[["open","close"]].min(axis=1)).all() and (p.high>=p[["open","close"]].max(axis=1)).all()
assert (p.volume%1==0).all()
p["volume"]=p.volume.astype(int)
save(p.reset_index(),"prices")

n = pd.read_csv("nvda_news_with_price(1).csv",parse_dates=["date"])
n.insert(0,"csv_row",n.index+2)
n["headline"]=n.title.str.replace(r"\s+- WSJ\s*$","",regex=True).str.replace(r"\s+"," ",regex=True).str.strip()
assert n.title.str.endswith(" - WSJ").all() and n.headline.str.len().gt(0).all()
n["source"]="WSJ"
n["price_close"]=n.date.map(p.close)
old=pd.to_numeric(n.close,errors="coerce")
check = old.notna() | n.close.isna()
assert np.allclose(old[check],n.price_close[check],equal_nan=True)
n["mentions_nvda"]=n.headline.str.contains(r"nvidia|\bnvda\b",case=False)
n["reason"]=np.select([old.isna() & n.close.notna() & n.link.duplicated(False),
                       n.headline.str.endswith(" - The Wall Street Journal"),
                       n.date<p.index.min()],["duplicate_action_row","quote_page","before_prices"],default="keep")
a=n[n.reason=="keep"].sort_values(["date","csv_row"]).copy()
assert a.link.is_unique and a.headline.is_unique
assert set(n[n.reason=="duplicate_action_row"].link)<=set(a.link)
save(n[n.reason!="keep"],"excluded")
a["signal_date"]=pd.merge_asof(a[["date"]],p.index.to_frame(index=False).rename(columns={"date":"signal_date"}),
    left_on="date",right_on="signal_date",direction="forward",allow_exact_matches=False).signal_date.to_numpy()
assert (a.signal_date.dropna()>a.loc[a.signal_date.notna(),"date"]).all()
save(a[["csv_row","date","signal_date","headline","source","mentions_nvda","price_close","link"]],"news")

official=pd.read_csv(out/"official_releases.csv",parse_dates=["date"])
assert official.url.is_unique and official.body.str.len().gt(500).all()
d=p[["adj_close"]].copy()
d["n_news"]=a.groupby("signal_date").size().reindex(d.index,fill_value=0)
d["n_direct"]=a.groupby("signal_date").mentions_nvda.sum().reindex(d.index,fill_value=0)
d["n_news_5d"]=d.n_news.rolling(5).sum().astype("Int64")
d["earnings_release"]=d.index.isin(official.loc[~official.title.str.contains("preliminary",case=False),"date"])
d["preliminary_release"]=d.index.isin(official.loc[official.title.str.contains("preliminary",case=False),"date"])
r=np.log(p.adj_close).diff()
d["log_return"]=r
d["past_vol_20d"]=r.rolling(20).std()*np.sqrt(252)
for h in (5,20):
    vol=r.rolling(h).std().shift(-h)*np.sqrt(252)
    d[f"future_vol_{h}d"]=vol
    d[f"end_{h}d"]=d.index.to_series().shift(-h)
    windows=np.lib.stride_tricks.sliding_window_view(np.diff(np.log(p.adj_close.to_numpy())),h)
    assert np.allclose(vol.iloc[:-h],windows.std(axis=1,ddof=1)*np.sqrt(252)) and vol.tail(h).isna().all()
assert d.n_news.sum()==a.signal_date.count()
save(d.reset_index(),"daily")
summary=d.groupby(d.index.year).agg(sessions=("n_news","size"),headlines=("n_news","sum"),covered=("n_news",lambda x:(x>0).sum()),two_plus=("n_news",lambda x:(x>=2).sum()),three_plus=("n_news",lambda x:(x>=3).sum()))
save(summary.rename_axis("year").reset_index(),"coverage")
print(summary,summary.sum(),n.reason.value_counts(),len(a),a.mentions_nvda.sum(),d.earnings_release.sum())
print(d.loc[d.n_news.idxmax()],d.n_news_5d.ge(3).sum(),(d.n_news.ge(3)&d.future_vol_5d.notna()).sum())
for file in out.glob("*.csv"):
    print(file.name,len(pd.read_csv(file)))


# Weeks ending Friday, assigned by signal date. Keep only weeks with a complete next week.
week=d.index.to_period("W-FRI")
w=d.groupby(week).agg(first_session=("n_news",lambda x:x.index.min()),
                      cutoff=("n_news",lambda x:x.index.max()),
                      n_news=("n_news","sum"),n_direct=("n_direct","sum"),
                      sessions=("n_news","size"),earnings=("earnings_release","max"),
                      vol=("log_return","std"))
assert (np.diff(w.index.asi8)==1).all()
w["next_week_vol"]=w.pop("vol").shift(-1)*np.sqrt(252)
w["next_week_end"]=w.cutoff.shift(-1)
w["next_week_sessions"]=w.sessions.shift(-1).astype("Int64")
assert w.n_news.sum()==d.n_news.sum()
save(w.iloc[:-1],"weekly")
print(w.iloc[:-1].n_news.ge(3).groupby(w.iloc[:-1].cutoff.dt.year).sum())
