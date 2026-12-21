"""Rebuild from candidates/ raw downloads and clean/ WSJ + price panel."""
from pathlib import Path
from collections import deque
import html, re, unicodedata
import pandas as pd

raw=Path("candidates")
out=Path("clean/expanded")
out.mkdir(parents=True,exist_ok=True)
daily=pd.read_csv("clean/daily.csv",parse_dates=["date"]).set_index("date")
assert daily.index.is_unique and daily.index.is_monotonic_increasing
mention=re.compile(r'nvidia|\bnvda\b',re.I)
def tidy(x):
    s=unicodedata.normalize('NFKC',html.unescape(x))
    s=re.sub(r'</?[a-zA-Z][^<>]{0,120}>|[\u200b\ufeff\u00ad]',' ',s)
    return ' '.join(s.split())
def key(x):
    return ' '.join(re.findall(r"\w+|[+%$−]|-(?=\d)",x.casefold().replace('’',"'")))
def save(df,name):
    path=out/(name+'.csv')
    df.to_csv(path,index=False,encoding='utf-8-sig',date_format='%Y-%m-%d')
    assert len(pd.read_csv(path,usecols=[0]))==len(df)

audit=[]
def prepare(d,name,field):
    d=d.copy()
    d['dataset']=name
    d['id']=name+':'+d.index.astype(str)
    d['reported_date']=d.date.astype(str)
    d['date']=pd.to_datetime(d.date,errors='coerce').dt.normalize()
    in_range=d.date.between(pd.Timestamp('2022-01-01'),daily.index.max())
    direct=d[field].str.contains(mention,na=False)
    audit.append(dict(dataset=name,raw_rows=len(d),invalid_or_missing_date=d.date.isna().sum(),
                      in_range=in_range.sum(),direct_in_range=(direct&in_range).sum()))
    d=d.loc[direct&in_range].copy()
    d[field]=d[field].map(tidy)
    return d

def align(d):
    positions=daily.index.searchsorted(d.date,side='right')
    d['signal_date']=daily.index.append(pd.DatetimeIndex([pd.NaT])).take(positions)
    assert ((d.signal_date>d.date)|d.signal_date.isna()).all()
    return d

parts=[]
for path in sorted(raw.glob('*.parquet')):
    x=pd.read_parquet(path)
    if 'Date' in x:
        x['date']=x.date.fillna(x.Date)
    parts.append(prepare(x,path.stem,'title'))
wsj=pd.read_csv('clean/news.csv').rename(columns={'headline':'title'})
wsj.index=wsj.csv_row
parts.append(prepare(wsj,'WSJ','title'))
cols=['id','dataset','date','reported_date','title','source','link','snippet','content']
h=pd.concat([x.reindex(columns=cols) for x in parts],ignore_index=True).fillna('')
h['source']=h.source.replace({'SeekingAlpha':'Seeking Alpha','DowJones':'Dow Jones'})
h['snippet']=h.snippet.map(tidy)
h['content']=h.content.map(tidy).str.replace(r'^It covers the following details:\s*','',regex=True)
h=h.rename(columns={'title':'headline','content':'excerpt'})
h['missing_source']=h.source.eq('')
h['reason']=''
h['duplicate_of']=''
conflict=h.link.ne('') & h.groupby('link').date.transform('nunique').gt(1)
h.loc[conflict,'reason']='link_date_conflict'
h.loc[h.dataset.str.startswith('atradebot') & h.date.dt.year.ne(2025),'reason']='outside_collection_year'
h.loc[h.headline.str.contains('\ufffd'),'reason']='encoding_damage'
h['norm']=h.headline.map(key)
h['priority']=h.source.ne('WSJ').astype(int)+h.missing_source.astype(int)
h=h.sort_values(['date','priority','id'])
# Same link or same normalized title within three calendar days.
links={}
recent={}
for row in h.itertuples():
    if row.reason: continue
    match=links.get(row.link)
    prev=recent.get(row.norm)
    if not match and prev and (row.date-prev.date).days<=3:
        match=prev.id
    if match:
        h.loc[row.Index,['reason','duplicate_of']]=['duplicate_link' if row.link in links else 'duplicate_title',match]
    else:
        recent[row.norm]=row
        if row.link: links[row.link]=row.id

# Retain uncertain matches for review. Never silently merge different forecasts.
def flag_similar(df,field,threshold):
    window=deque()
    flags={}
    for row in df.itertuples():
        while window and (row.date-window[0][0]).days>3: window.popleft()
        words=key(getattr(row,field)).split()
        tokens=set(zip(words,words[1:]))
        if len(tokens)>=5:
            for _,other,oid in reversed(window):
                if min(len(tokens),len(other))>=threshold*max(len(tokens),len(other)) and len(tokens&other)>=threshold*len(tokens|other):
                    flags[row.id]=oid
                    break
            window.append((row.date,tokens,row.id))
    return df.id.map(flags).fillna('')

h=h.drop(columns=['priority','norm'])
save(h[h.reason!=''],'headline_exclusions')
print(h.reason.value_counts())
news=align(h[h.reason==''].drop(columns=['reason','duplicate_of']).copy())
news['similar_to']=flag_similar(news,'headline',0.70)
news['repeated_title']=news.headline.map(key).duplicated(keep=False)
news['core']=~news.missing_source & news.similar_to.eq('')
assert news.id.is_unique and news.loc[news.link.ne(''),'link'].is_unique
assert news.headline.str.contains(mention).all()
save(news,'headlines')
save(news[news.core],'headlines_core')

b=prepare(pd.read_csv(raw/'Tech-Stocks-News.csv').rename(columns={'headline':'text'}),'Tech-Stocks-News','text')
b=b.sort_values(['date','id'])
b['norm']=b.text.map(key)
b['duplicate_of']=b.groupby('norm').id.transform('first')
dup=b.id!=b.duplicate_of
save(b.loc[dup,['id','date','duplicate_of']],'text_duplicates')
b=align(b.loc[~dup].drop(columns=['norm','duplicate_of']).copy())
b['similar_to']=flag_similar(b,'text',0.80)
b['lead_mention']=b.text.str[:500].str.contains(mention)
b['mentions']=b.text.str.count(mention)
def context(text):
    sentences=re.split(r'(?<=[.!?])\s+',text)
    return ' '.join(dict.fromkeys(s for s in sentences if mention.search(s)))
b['nvda_sentences']=b.text.map(context)
assert b.nvda_sentences.str.contains(mention).all()
save(b,'long_text')
save(pd.DataFrame(audit),'input_counts')

panel=daily.drop(columns=['n_news','n_direct','n_news_5d'])
for name,frame in [('headlines',news),('core',news[news.core]),('texts',b),('lead_texts',b[b.lead_mention & b.similar_to.eq('')])]:
    panel['n_'+name]=frame.groupby('signal_date').size().reindex(panel.index,fill_value=0)
    assert panel['n_'+name].sum()==frame.signal_date.count()
panel['n_source_labels']=news[news.core].groupby('signal_date').source.nunique().reindex(panel.index,fill_value=0)
panel['core_3_plus']=panel.n_core.ge(3)
panel['core_3_multi']=panel.core_3_plus & panel.n_source_labels.ge(2)
panel['core_3_vol5']=panel.core_3_plus & panel.future_vol_5d.notna()
save(panel.reset_index(),'daily')
summary=panel.groupby(panel.index.year).agg(headlines=('n_headlines','sum'),core=('n_core','sum'),
    texts=('n_texts','sum'),lead_texts=('n_lead_texts','sum'),days_2=('n_core',lambda s:s.ge(2).sum()),
    days_3=('core_3_plus','sum'),days_3_multi=('core_3_multi','sum'),days_3_vol5=('core_3_vol5','sum'))
save(summary.rename_axis('year').reset_index(),'coverage')
print(summary.to_string(),summary.sum(),len(news),news.core.sum(),len(b),b.similar_to.ne('').sum())
print(news.groupby('dataset').core.agg(['size','sum']),news.similar_to.ne('').sum(),news.signal_date.isna().sum())

