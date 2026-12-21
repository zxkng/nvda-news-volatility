from pathlib import Path
import requests
base='https://huggingface.co/ProsusAI/finbert/resolve/main/'
out=Path('processed/finbert')
out.mkdir(exist_ok=True,parents=True)
for name in ['vocab.txt','config.json','tokenizer_config.json','special_tokens_map.json']:
    r=requests.get(base+name,timeout=25)
    r.raise_for_status()
    if name.endswith('.json'): print(name,r.json())
    else: print(len(r.content.splitlines()))
    (out/name).write_bytes(r.content)
