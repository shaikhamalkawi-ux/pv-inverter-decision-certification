from pathlib import Path
import json,re
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];d=pd.read_csv(ROOT/'results/summary_all.csv');cols=['ref_low','actual_low','ref_all','actual_all','ref_attempts','actual_attempts'];rows=[]
for line in (ROOT/'reference/slotprotect_main.tex').read_text().splitlines():
    if not line.startswith('7333 &'):continue
    z=line.split('&');reg=int(z[1].strip()[1:]);expected=[int(re.sub(r'[^0-9]','',x)) for x in z[2:]];r=d[(d.layout=='7333')&(d.year==2023)&(d.B==12)&(d.regime==reg)];assert len(r)==1
    got=[int(r.iloc[0][c]) for c in cols];assert expected==got,(expected,got);rows.append(dict(regime=reg,matched=len(cols),fields=dict(zip(cols,got))))
assert len(rows)==3
(ROOT/'results/PUBLISHED_7333_QA.json').write_text(json.dumps(dict(rows=rows,fields_matched=18,scope='All printed 7333 2023 cap-12 counts, not historical byte identity. Artificial masks at other sites differ.'),indent=2)+'\n')
