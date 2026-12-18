import pathlib,json,re
p=pathlib.Path('index.html');s=p.read_text();a=s.index('const hssTranslationRows = ')+len('const hssTranslationRows = ');b=s.index(';\nconst hssLangs',a);rows=json.loads(s[a:b]);extra='''Išankstinė sąskaita|Pro forma invoice|Factura proforma|Счёт-проформа|Faktura pro forma
Išankstinė sąskaita / Pro forma|Pro forma invoice|Factura proforma|Счёт-проформа|Faktura pro forma
TESTAS – ne mokestinė sąskaita|TEST – not a tax invoice|PRUEBA – no es factura fiscal|ТЕСТ – не налоговый счёт|TEST – nie jest fakturą podatkową
Pardavėjas|Seller|Vendedor|Продавец|Sprzedawca
Nenustatyta|Not set|Sin configurar|Не задано|Nie ustawiono
Grąžinamas užstatas|Refundable deposit|Fianza reembolsable|Возвратный залог|Kaucja zwrotna
Mokėtina suma|Amount payable|Importe a pagar|К оплате|Kwota do zapłaty
Kaina su IGIC, kai taikomas. Užstatas atskirai.|Price includes IGIC where applicable. Deposit separate.|Precio con IGIC cuando proceda. Fianza aparte.|Цена включает IGIC, если применимо. Залог отдельно.|Cena zawiera IGIC, jeśli dotyczy. Kaucja osobno.
Mokėjimo būdas|Payment method|Método de pago|Способ оплаты|Metoda płatności
Gavėjas|Beneficiary|Beneficiario|Получатель|Odbiorca
Nenustatyta – pavedimo neatlikti|Not set – do not transfer|Sin configurar – no transferir|Не задано – не переводить|Nie ustawiono – nie przelewać
Mokėjimo paskirtis|Payment reference|Concepto del pago|Назначение платежа|Tytuł przelewu
Spausdinti / išsaugoti PDF|Print / save PDF|Imprimir / guardar PDF|Печать / сохранить PDF|Drukuj / zapisz PDF
Paslauga|Service|Servicio|Услуга|Usługa
Suma|Amount|Importe|Сумма|Kwota
Klientas|Customer|Cliente|Клиент|Klient
Data|Date|Fecha|Дата|Data
Nr.|No.|N.º|№|Nr.''';keys={r[0] for r in rows};rows += [r.split('|') for r in extra.splitlines() if r.split('|')[0] not in keys];s=s[:a]+json.dumps(rows,ensure_ascii=False)+s[b:];start=s.index('function showInvoice(');end=s.index('\n',start);f=s[start:end];f=f.replace('<html lang="lt">','<html lang="${language.toLowerCase()}">');
for row in extra.splitlines():
 k=row.split('|')[0]; f=f.replace('>'+k+'<','>${esc(hssTranslate('+json.dumps(k,ensure_ascii=False)+'))}<').replace('>'+k+': ','>${esc(hssTranslate('+json.dumps(k,ensure_ascii=False)+'))}: ').replace('>'+k+' ${','>${esc(hssTranslate('+json.dumps(k,ensure_ascii=False)+'))} ${').replace("||'"+k+"'","||hssTranslate("+json.dumps(k,ensure_ascii=False)+")")
f=f.replace('esc(paymentLabels[i.payment])','esc(hssTranslate(paymentLabels[i.payment]||""))');s=s[:start]+f+s[end:];s=s.replace('V0.7.0-alpha15 MOBILE TEST','V0.7.0-alpha16 MOBILE TEST');p.write_text(s);pathlib.Path('translations.tsv').write_text('\n'.join('\t'.join(r) for r in rows)+'\n')
