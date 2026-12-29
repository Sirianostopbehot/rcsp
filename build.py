from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen, Request
import json,re

base='https://www.cspla.ru/'
root=Path('work/site')
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[]; self.headings=[]; self.active=[]; self.text=[]; self.hidden=0
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in ('script','style'): self.hidden+=1
        if tag=='a' or tag in ('h1','h2','h3','h4'):
            self.active.append([tag,attrs.get('href',''),[]])
    def handle_data(self,data):
        if self.hidden:return
        if data.strip():
            self.text.append(data.strip())
            for a in self.active:a[2].append(data.strip())
    def handle_endtag(self,tag):
        if tag in ('script','style'): self.hidden=max(0,self.hidden-1)
        if self.active and self.active[-1][0]==tag:
            t,href,parts=self.active.pop()
            label=' '.join(parts).strip()
            if tag=='a' and href:self.links.append((href,label))
            elif label:self.headings.append(label)
def parse(data):
    p=Page();p.feed(data);return p
from datetime import datetime, timezone
from html import escape
import secrets,sys
offline='--offline' in sys.argv
out=Path('public')
out.mkdir(exist_ok=True)
def get(path):
    if not re.fullmatch('[a-z0-9-]+',path): raise ValueError(path)
    if offline:
        data=(root/(path+'.html')).read_text()
    else:
        with urlopen(Request(base+path,headers={'User-Agent':'RCSP reference updater/1.0'}),timeout=25) as r:
            if not r.url.startswith(base): raise ValueError(r.url)
            data=r.read(3000000).decode('utf8')
    p=parse(data)
    start=p.text.index('Электронная регистрация')+1
    end=p.text.index('Сообщить о допинге',start)
    body=p.text[start:end]
    if not body or '404' in body[0] or len(body)>1500: raise ValueError(path)
    links={}
    for href,label in p.links:
        url=urljoin(base,href)
        if label and label in body and url.startswith(base) and re.fullmatch(r'[a-zA-Z0-9./_-]+',url[len(base):]):
            links[label]=url
    return body,links

stamp='Архив 29.12.2026' if offline else datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
code=secrets.token_hex(5).upper()
def link(url,label):
    return '<a href="'+escape(url)+'">'+escape(label)+'</a>'
def write(name,title,content):
    html='<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+escape(title)+'</title><style>body{max-width:48rem;margin:auto;padding:2rem;font:18px/1.55 system-ui;color:#17283f}a{color:#0757ae}small{color:#475569}</style><main><h1>'+escape(title)+'</h1><small>Сборка '+stamp+' · Код версии '+code+'</small>'+content+'</main></html>'
    (out/(name+'.html')).write_text(html)
index=[]
def section(name,path,year=''):
    body,links=get(path)
    title=(year+' '+body[0]).strip()
    if name=='calendar' and not any(re.fullmatch('20[0-9]{2} год',x) for x in links): raise ValueError(path)
    items=['<p>'+link(base+path,'Источник РЦСП')+'</p>']
    if name=='info':
        body=body[:body.index('История организации')]
        items.append('<p>На сайте встречаются разные часы работы в пятницу. Уточните по телефону перед визитом.</p>')
    for line in body[1:]:
        items.append('<p>'+(link(links[line],line) if line in links else escape(line))+'</p>')
    write(name,title,''.join(items))
    index.append('<p>'+link(name+'.html',title)+' · '+link(base+path,'РЦСП')+'</p>')
    return links
years=section('calendar','sports-mass-work')
for title in sorted((x for x in years if re.fullmatch(r'20\d\d год',x)),reverse=True)[:2]:
    year=title[:4]
    links=section('year'+year,years[title].split('/')[-1])
    for label,url in links.items():
        if 'календарь' in label.lower():
            section('plan'+year,url.split('/')[-1],year)
for name,path in [('info','basic-information'),('entry','registration'),('join','join-to-us'),('judges','recertification'),('rules','rules'),('teams','documents8'),('rank','evsk'),('records','records'),('doping','anti-doping')]:
    section(name,path)
write('index','Справочник РЦСП по лёгкой атлетике','<p>Краснодарский край. Сводка открытых страниц. Для точных условий сверяйте документы нужного года.</p>'+''.join(index))
print(stamp,code,len(index))
