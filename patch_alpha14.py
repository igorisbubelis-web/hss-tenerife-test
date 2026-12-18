from pathlib import Path
import json
p=Path('index.html');s=p.read_text().replace('V0.7.0-alpha13','V0.7.0-alpha14')
s=s.replace('base,rate,deductible){','base,rate,deductible,irpfDeductible=deductible){',1).replace('[base,rate,deductible].every','[base,rate,deductible,irpfDeductible].every',1).replace('deductible>100)throw','deductible>100||irpfDeductible<0||irpfDeductible>100)throw',1).replace("deductible:kind==='expense'?deductible:0};","deductible:kind==='expense'?deductible:0,irpfDeductible:kind==='expense'?irpfDeductible:0};",1).replace('r.net*r.deductible/100','r.net*(r.irpfDeductible??r.deductible)/100',1)
s=s.replace('Išlaidų atskaitoma dalis (%) – preliminariai abiem mokesčiams','IGIC atskaitoma dalis (%)').replace('<button>Registruoti dokumentą</button>','<label>IRPF atskaitoma dalis (%)<input name="irpfDeductible" type="number" min="0" max="100" step="0.01" value="0" required></label><button>Registruoti dokumentą</button>',1).replace('+f.deductible.value);','+f.deductible.value,+f.irpfDeductible.value);',1).replace('deductible_pct\\n','igic_deductible_pct,irpf_deductible_pct\\n',1).replace('r.vat/100,r.deductible].map','r.vat/100,r.deductible,r.irpfDeductible??r.deductible].map',1)
rows=[['IGIC atskaitoma dalis (%)','Deductible IGIC share (%)','Porcentaje deducible de IGIC (%)','Вычитаемая доля IGIC (%)','Odliczalna część IGIC (%)'],['IRPF atskaitoma dalis (%)','Deductible IRPF share (%)','Porcentaje deducible de IRPF (%)','Вычитаемая доля IRPF (%)','Odliczalna część IRPF (%)']]
a=s.index('const hssTranslationRows = ')+len('const hssTranslationRows = ');b=s.index(';\n',a);old=json.loads(s[a:b]);s=s[:a]+json.dumps(old+rows,ensure_ascii=False)+s[b:];p.write_text(s)
with Path('translations.tsv').open('a') as f:
 for row in rows:f.write('\t'.join(row)+'\n')
