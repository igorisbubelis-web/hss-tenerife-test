import json,pathlib
p=pathlib.Path('index.html');s=p.read_text();a=s.index('const hssTranslationRows = ')+len('const hssTranslationRows = ');b=s.index(';\nconst hssLangs',a);rows=json.loads(s[a:b]); changes=[
('Laikomas užstatas ${money(d.held/100)} · grąžinta ${money(d.returned/100)} · išskaityta ${money(d.retained/100)}',['Laikomas užstatas {0} · grąžinta {1} · išskaityta {2}','Deposit held {0} · refunded {1} · retained {2}','Fianza en custodia {0} · devuelta {1} · retenida {2}','Залог на хранении {0} · возвращено {1} · удержано {2}','Kaucja w depozycie {0} · zwrócono {1} · potrącono {2}'],'money(d.held/100),money(d.returned/100),money(d.retained/100)'),
('Valdymo nusidėvėjimas (ne mokestinis): ${money(d.acc)} · likutinė vertė ${money(d.book)} · ${months} mėn.',['Valdymo nusidėvėjimas (ne mokestinis): {0} · likutinė vertė {1} · {2} mėn.','Management depreciation (not tax): {0} · book value {1} · {2} months','Amortización de gestión (no fiscal): {0} · valor contable {1} · {2} meses','Управленческая амортизация (не налоговая): {0} · остаточная стоимость {1} · {2} мес.','Amortyzacja zarządcza (nie podatkowa): {0} · wartość księgowa {1} · {2} mies.'],'money(d.acc),money(d.book),months'),
('${hssTranslate("Pajamos")} ${money(v.r)} · išlaidos ${money(v.e)} · rezultatas ${money(v.net)}',['Pajamos {0} · išlaidos {1} · rezultatas {2}','Income {0} · expenses {1} · result {2}','Ingresos {0} · gastos {1} · resultado {2}','Доходы {0} · расходы {1} · результат {2}','Przychody {0} · wydatki {1} · wynik {2}'],'money(v.r),money(v.e),money(v.net)'),
('užstatas ${money(x.deposit)}',['užstatas {0}','deposit {0}','fianza {0}','залог {0}','kaucja {0}'],'money(x.deposit)')]
for old,row,args in changes:
 assert s.count(old)==1,old
 assert row[0] not in {r[0] for r in rows}
 rows.append(row)
s=s[:a]+json.dumps(rows,ensure_ascii=False)+s[b:]
for old,row,args in changes:s=s.replace(old,"${esc(hssFormat("+json.dumps(row[0],ensure_ascii=False)+","+args+"))}")
s=s.replace('V0.7.0-alpha18 MOBILE TEST','V0.7.0-alpha19 MOBILE TEST');p.write_text(s);pathlib.Path('translations.tsv').write_text('\n'.join('\t'.join(r) for r in rows)+'\n')
