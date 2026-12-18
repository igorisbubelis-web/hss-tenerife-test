from pathlib import Path
p=Path('index.html');s=p.read_text();s=s.replace("mode=0,category=-1,filter=3","mode=0,category=0,filter=3",1).replace("mode=0;category=-1;render()","mode=0;category=0;render()")
s=s.replace('data-cat="1"','data-cat="TEMP"',1).replace('data-cat="2"','data-cat="1"',1).replace('data-cat="TEMP"','data-cat="2"',1)
s=s.replace("forEach((b,i)=>{b.textContent=l[i+1]","forEach((b)=>{const i=Number(b.dataset.cat);b.textContent=l[i+1]",1).replace('(mode?[0,1,2,3]:[0,1,2])','(mode?[0,2,1,3]:[0,2,1])',1)
s=s.replace('V0.7.0-alpha33','V0.7.0-alpha34');s=s.replace("function pricing(c){if(c===1)return rentalCards();if(c===0)return table(periods.map", "function pricing(c){if(c===1)return rentalCards();if(c===0)return `<h3>${({LT:'Valandinis meistro darbas',EN:'Hourly handyman work',ES:'Trabajo por horas',RU:'Почасовая работа мастера',PL:'Praca godzinowa fachowca'})[language]}</h3>`+table(periods.map",1)
p.write_text(s)
p=Path('direct_nav_test.py');s=p.read_text().replace("['0','1','2']","['0','2','1']").replace('Array.from({length:3},()=>({setAttribute','[0,2,1].map(cat=>({dataset:{cat:String(cat)},setAttribute').replace('buttons[1]','buttons[2]');p.write_text(s)
