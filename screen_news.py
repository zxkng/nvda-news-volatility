from pathlib import Path
import pandas as pd

folder = Path('candidates')
tables=[]
for f in sorted(folder.glob('*.parquet')):
    d=pd.read_parquet(f)
    if 'Date' in d:
        d['date']=d.date.fillna(d.Date)
    d['date']=pd.to_datetime(d.date,errors='coerce').dt.normalize()
    d=d[d.title.str.contains(r'nvidia|\bnvda\b',case=False,na=False)&d.date.between('2022-01-01','2026-12-18')].copy()
    d['dataset']=f.stem
    tables.append(d.reindex(columns=['date','title','source','link','snippet','content','dataset']))

def key(t):
    return t.str.casefold().str.replace(r'[\W_]+','',regex=True)

a=pd.concat(tables,ignore_index=True).sort_values('date',kind='stable')
a['key']=key(a.title)
a=a[~a.key.isin(key(pd.read_csv('clean/news.csv').headline))].drop_duplicates('key')
print(a.groupby('dataset').date.agg(['size','min','max']))
print(a.groupby(a.date.dt.year).size(),len(a))
print(a.groupby('dataset').title.first().str[:65].to_list())
a['missing_source']=a.source.isna()
a['date_review']=(a.dataset.str.startswith('atradebot') & (a.date.dt.year!=2025))
a.drop(columns='key').to_csv(folder/'nvda_candidates.csv',encoding='utf-8-sig',index=False)


# The "headline" field contains long text, so do not mix it with headlines.
b=pd.read_csv(folder/'Tech-Stocks-News.csv').rename(columns={'headline':'text'})
b=b[b.date.between('2022-01-01','2024-01-30') & b.text.str.contains(r'nvidia|\bnvda\b',case=False,na=False)].sort_values('date')
b=b.drop_duplicates('text')
print(b.groupby(b.date.str[:4]).date.agg(['size','nunique']),len(b))
b.to_csv(folder/'nvda_long_text.csv',encoding='utf-8-sig',index=False)
