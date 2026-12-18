import json,pathlib
p=pathlib.Path('index.html');s=p.read_text();a=s.index('const hssTranslationRows = ')+len('const hssTranslationRows = ');b=s.index(';\nconst hssLangs',a);rows=json.loads(s[a:b]);extra=[['Gauta suma (€)','Amount received (€)','Importe recibido (€)','Полученная сумма (€)','Otrzymana kwota (€)'],['Suma EUR','Amount in EUR','Importe en EUR','Сумма в EUR','Kwota w EUR'],['Naudingo tarnavimo laikas mėnesiais','Useful life in months','Vida útil en meses','Срок полезного использования в месяцах','Okres użytkowania w miesiącach']];keys={r[0] for r in rows};rows.extend(r for r in extra if r[0] not in keys);s=s[:a]+json.dumps(rows,ensure_ascii=False)+s[b:];
for r in extra:
 old="prompt('"+r[0]+"'";assert s.count(old)==1;s=s.replace(old,"prompt(hssTranslate('"+r[0]+"')")
s=s.replace('V0.7.0-alpha16 MOBILE TEST','V0.7.0-alpha17 MOBILE TEST');p.write_text(s);pathlib.Path('translations.tsv').write_text('\n'.join('\t'.join(r) for r in rows)+'\n')
