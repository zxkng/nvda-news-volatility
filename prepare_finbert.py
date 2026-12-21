"""Local validation and FinBERT tokenization. Run after clean_downloads.py."""
import json, re, unicodedata, hashlib
from pathlib import Path
from bisect import bisect_right
import pandas as pd
import numpy as np
from tokenizers import BertWordPieceTokenizer

out=Path('processed')
model=out/'finbert'
cfg=json.loads((model/'config.json').read_text())
tc=json.loads((model/'tokenizer_config.json').read_text())
tok=BertWordPieceTokenizer(str(model/'vocab.txt'),lowercase=tc['do_lower_case'])
assert tok.get_vocab_size()==cfg['vocab_size']
limit=min(cfg['max_position_embeddings'],tc['model_max_length'])
cls,sep,unk=[tok.token_to_id(tc[k+'_token']) for k in ('cls','sep','unk')]
assert (cls,sep,unk,limit)==(101,102,100,512)
def read(name):
    return pd.read_csv('clean/expanded/'+name+'.csv',keep_default_na=False)
def save(d,name):
    d.to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
h,c,b=map(read,['headlines','headlines_core','long_text'])
daily=pd.read_csv('clean/expanded/daily.csv')
p=pd.read_csv('clean/prices.csv')
dates=p.date.tolist()
assert dates==sorted(set(dates))==daily.date.tolist()
assert np.array_equal(p.adj_close,daily.adj_close) and (p.adj_close>0).all()
r=np.diff(np.log(p.adj_close.to_numpy()))
assert np.allclose(daily.log_return,[np.nan,*r],equal_nan=True)
for horizon in (5,20):
    expected=[np.std(r[i:i+horizon],ddof=1)*np.sqrt(252) for i in range(len(r)-horizon+1)]
    assert np.allclose(daily[f'future_vol_{horizon}d'],expected+[np.nan]*horizon,equal_nan=True)
    assert daily[f'end_{horizon}d'].fillna('').tolist()==dates[horizon:]+['']*horizon
assert np.allclose(daily.past_vol_20d,[np.nan]*20+expected,equal_nan=True)
pd.testing.assert_frame_equal(h[h.core].reset_index(drop=True),c)
assert h[h.link!=''].link.is_unique and b.text.is_unique
assert not set(h.id)&set(b.id)
counts=read('input_counts').set_index('dataset').direct_in_range
for d,ex in [(h,'headline_exclusions'),(b,'text_duplicates')]:
    rejected=read(ex)
    assert pd.concat([d.id,rejected.id]).is_unique
    assert set(rejected.duplicate_of)-{''}<=set(d.id)
    assert len(d)+len(rejected)==counts.loc[d.dataset.unique()].sum()
for d,col in [(h,'n_headlines'),(c,'n_core'),(b,'n_texts'),(b[b.lead_mention & (b.similar_to=='')],'n_lead_texts')]:
    assert d.signal_date.tolist()==[(dates+[''])[bisect_right(dates,x)] for x in d.date]
    assert d.signal_date.value_counts().reindex(dates,fill_value=0).tolist()==daily[col].tolist()
assert c.groupby('signal_date').source.nunique().reindex(dates,fill_value=0).tolist()==daily.n_source_labels.tolist()

def clean(s):
    s=unicodedata.normalize('NFKC',s).translate(str.maketrans({'’':"'",'‘':"'",'“':'"','”':'"','−':'-','\ufffd':' '}))
    s=re.sub(r'https?://[^\s<>]+',' ',s,flags=re.I)
    return ' '.join(s.split())
def split(enc):
    # Prefer a sentence boundary in the last 160 tokens. Never cut inside a word if possible.
    ids,tokens=enc.ids,enc.tokens
    start=0
    while start<len(ids):
        stop=min(len(ids),start+limit-2)
        if stop<len(ids):
            for j in range(stop,stop-160,-1):
                if tokens[j-1] in ('!','?','.') and enc.offsets[j][0]>enc.offsets[j-1][1]:
                    stop=j
                    break
            while stop>start+1 and tokens[stop].startswith('##'):
                stop-=1
        yield [cls]+ids[start:stop]+[sep]
        start=stop

stats=[]
review=[]
for frame,field in [(h,'headline'),(h,'snippet'),(h,'excerpt'),(b,'nvda_sentences'),(b,'text')]:
    docs=[]
    segments=[]
    for item in frame.loc[frame[field]!=''].itertuples():
        original=getattr(item,field)
        s=clean(original)
        enc=tok.encode(s,add_special_tokens=False)
        assert enc.ids and len(enc.ids)==len(enc.offsets)
        parts=list(split(enc))
        assert [i for part in parts for i in part[1:-1]]==enc.ids
        if len(parts)==1: assert parts[0]==tok.encode(s).ids
        for j,ids in enumerate(parts):
            assert 2<len(ids)<=limit
            segments.append((item.id,j,len(ids),ids))
        unknown=enc.ids.count(unk)
        damage='\ufffd' in original
        if unknown or damage:
            examples=[s[a:z] for (a,z),i in zip(enc.offsets,enc.ids) if i==unk]
            review.append((field,item.id,damage,unknown,' | '.join(examples[:5])))
        row=dict(id=item.id,date=item.date,signal_date=item.signal_date,dataset=item.dataset,
                 source=getattr(item,'source',''),core=getattr(item,'core',None),clean_text=s,
                 token_count=len(enc.ids),chunks=len(parts),unk_count=unknown,encoding_issue=damage)
        if field=='headline':
            row.update(wordpieces=' '.join(enc.tokens),input_ids=json.dumps(parts[0]))
            assert len(parts)==1
        docs.append(row)
    df=pd.DataFrame(docs)
    chunks=pd.DataFrame(segments,columns=['id','chunk_index','length','input_ids'])
    chunks.to_parquet(out/(field+'_chunks.parquet'),index=False,compression='zstd')
    stored=pd.read_parquet(out/(field+'_chunks.parquet'))
    assert stored.id.tolist()==chunks.id.tolist()
    assert all(np.array_equal(a,z) for a,z in zip(stored.input_ids,chunks.input_ids))
    df.to_parquet(out/(field+'.parquet'),index=False,compression='zstd')
    if field=='headline':
        save(df,'headlines')
        save(df[df.core],'headlines_core')
    stats.append(dict(field=field,documents=len(df),tokens=df.token_count.sum(),median=df.token_count.median(),
        p95=df.token_count.quantile(.95,interpolation='higher'),maximum=df.token_count.max(),
        split_docs=(df.chunks>1).sum(),chunks=len(chunks),unknown_tokens=df.unk_count.sum(),
        encoding_issues=df.encoding_issue.sum(),missing_signal=(df.signal_date=='').sum()))
    print(stats[-1],flush=True)
save(pd.DataFrame(stats),'token_summary')
save(pd.DataFrame(review,columns=['field','id','encoding_issue','unk_count','examples']),'review')
summary={'vocab_sha256':hashlib.sha256((model/'vocab.txt').read_bytes()).hexdigest(),
         'trading_days':len(daily),'core':len(c),'core_aligned':int((c.signal_date!='').sum()),
         'core_3_vol5':int(((daily.n_core>=3)&daily.future_vol_5d.notna()).sum()),
         'core_3_multi_vol5':int(((daily.n_core>=3)&(daily.n_source_labels>=2)&daily.future_vol_5d.notna()).sum()),
         'core_unknown_tokens':int(pd.read_csv(out/'headlines_core.csv').unk_count.sum()),
         'checks':'passed'}
(out/'validation.json').write_text(json.dumps(summary,indent=2))
print(summary)
