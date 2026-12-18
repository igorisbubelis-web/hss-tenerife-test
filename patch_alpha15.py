import json,re,pathlib
p=pathlib.Path('index.html'); s=p.read_text(); a=s.index('const hssTranslationRows = ')+len('const hssTranslationRows = '); b=s.index(';\nconst hssLangs',a); rows=json.loads(s[a:b]); extra='''Saugykla pilna|Storage is full|Almacenamiento lleno|Хранилище заполнено|Pamięć jest pełna
Pirmiausia registruokite mokėjimą|Record a payment first|Registre primero un pago|Сначала зарегистрируйте платёж|Najpierw zarejestruj płatność
Patikrinkite pasiūlymą|Check the quote|Revise el presupuesto|Проверьте предложение|Sprawdź ofertę
Neteisingi kainodaros duomenys|Invalid pricing data|Datos de precios no válidos|Неверные данные цен|Nieprawidłowe dane cenowe
Nepavyko išsaugoti|Could not save|No se pudo guardar|Не удалось сохранить|Nie udało się zapisać
Leiskite atverti naują langą|Allow pop-up windows|Permita abrir ventanas emergentes|Разрешите всплывающие окна|Zezwól na wyskakujące okna
1–600 mėn.|1–600 months|1–600 meses|1–600 месяцев|1–600 miesięcy
Datos netinkamos arba inventorius užimtas|Invalid dates or equipment unavailable|Fechas no válidas o equipo no disponible|Неверные даты или оборудование занято|Nieprawidłowe daty lub sprzęt niedostępny
Dokumentas jau registruotas|Document already registered|Documento ya registrado|Документ уже зарегистрирован|Dokument już zarejestrowany
Netinkama data, dokumentas arba tipas|Invalid date, document or type|Fecha, documento o tipo no válido|Неверная дата, документ или тип|Nieprawidłowa data, dokument lub typ
Netinkama suma arba procentas|Invalid amount or percentage|Importe o porcentaje no válido|Неверная сумма или процент|Nieprawidłowa kwota lub procent
Nepakanka laikomo užstato|Insufficient deposit held|Depósito retenido insuficiente|Недостаточно удерживаемого залога|Niewystarczająca kaucja
Netinkama suma|Invalid amount|Importe no válido|Неверная сумма|Nieprawidłowa kwota
Netinkama operacija|Invalid operation|Operación no válida|Недопустимая операция|Nieprawidłowa operacja
Suma viršija skolą arba lygi nuliui|Amount exceeds debt or is zero|El importe supera la deuda o es cero|Сумма превышает долг или равна нулю|Kwota przekracza dług lub wynosi zero
Užsakymas nepatvirtintas|Order not confirmed|Pedido no confirmado|Заказ не подтверждён|Zamówienie niepotwierdzone
Viršytas užstatas|Deposit exceeded|Depósito excedido|Превышен залог|Przekroczono kaucję'''; keys={r[0] for r in rows}; new=[x.split('|') for x in extra.splitlines() if x.split('|')[0] not in keys]; rows+=new;s=s[:a]+json.dumps(rows,ensure_ascii=False)+s[b:]; s=re.sub(r'alert\((?!hssTranslate\()([^()]+)\)',r'alert(hssTranslate(\1))',s);s=s.replace('V0.7.0-alpha14 MOBILE TEST','V0.7.0-alpha15 MOBILE TEST');p.write_text(s);pathlib.Path('translations.tsv').write_text('\n'.join('\t'.join(r) for r in rows)+'\n');print(len(new),len(rows))
