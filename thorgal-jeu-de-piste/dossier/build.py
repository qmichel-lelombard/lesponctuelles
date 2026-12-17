import json, math, os, re
Z=16
def px(lat,lon):
    n=2**Z; return ((lon+180)/360*n*256, (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n*256)
LON0,LON1,LAT0,LAT1=0.1452,0.1682,45.6574,45.6466
(ax,ay),(bx,by)=px(LAT0,LON0),px(LAT1,LON1)
W,H=820,int(820*(by-ay)/(bx-ax)); S=W/(bx-ax)
def P(lat,lon):
    x,y=px(lat,lon); return ((x-ax)*S,(y-ay)*S)
tiles=''
for f in sorted(os.listdir('geo/tiles')):
    x,y=map(int,f[:-4].split('_'))
    tiles+=f'<img src="geo/tiles/{f}" style="left:{(x*256-ax)*S:.1f}px;top:{(y*256-ay)*S:.1f}px;width:{256*S+.6:.1f}px;height:{256*S+.6:.1f}px">'
co=json.load(open('geo/main.json'))['routes'][0]['geometry']['coordinates']
pts=' '.join(f'{P(la,lo)[0]:.1f},{P(la,lo)[1]:.1f}' for lo,la in co)
stops=[(1,45.6555423,0.151128,'Musée de la BD','r'),(2,45.6523109,0.1526838,'38 avenue de Cognac','l'),
       (3,45.6510782,0.1559756,'Le Gros Corbeau','r'),(4,45.648264,0.1587197,'Charente Libre','l'),(5,45.6487481,0.1619589,'Stand · Monde des bulles','r')]
mk=''
for n,la,lo,name,side in stops:
    x,y=P(la,lo)
    mk+=f'<circle cx="{x:.1f}" cy="{y:.1f}" r="15" fill="#a3241b" stroke="#fff" stroke-width="3"/><text x="{x:.1f}" y="{y+5.5:.1f}" text-anchor="middle" class="mn">{n}</text>'
    w=len(name)*7.6+18
    lx = x+22 if side=='r' else x-22-w
    mk+=f'<rect x="{lx:.1f}" y="{y-13:.1f}" width="{w:.0f}" height="26" rx="4" fill="#1d1916"/><text x="{lx+9:.1f}" y="{y+5:.1f}" class="ml">{name}</text>'
gx,gy=P(45.6534164,0.1649997)
mk+=f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="8" fill="#fff" stroke="#1d1916" stroke-width="3"/><rect x="{gx-98:.1f}" y="{gy-13:.1f}" width="84" height="26" rx="4" fill="#fff" stroke="#1d1916"/><text x="{gx-89:.1f}" y="{gy+5:.1f}" class="ml" style="fill:#1d1916">Gare SNCF</text>'
MAP=f'''<div class="map" style="width:{W}px;height:{H}px"><div class="tiles">{tiles}</div>
<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}"><polyline points="{pts}" fill="none" stroke="#fff" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/><polyline points="{pts}" fill="none" stroke="#a3241b" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>{mk}</svg></div>'''
R={'J':'M8 7L3 12L8 17M12 13L17 18L12 23','O':'M10 3L17 11L3 29M10 3L3 11L17 29','L':'M6 3V29M6 3L15 12','A':'M6 3V29M6 3L15 10M6 11L15 18',
'N':'M10 3V29M4 12L16 19','T':'M10 3V29M3 11L10 3L17 11','H':'M5 3V29M15 3V29M5 12L15 19','Z':'M10 3V29M3 4L10 14L17 4','I':'M10 3V29',
'R':'M6 3V29M6 3L14 9L6 15L15 29','G':'M4 5L16 27M16 5L4 27','?':''}
def rune(c): return f'<svg class="rune" viewBox="0 0 20 32"><path d="{R[c]}" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
def stone(c,n):
    inner = rune(c) if c!='?' else '<b>?</b>'
    return f'<div class="stone{" gold" if "or" in n else ""}">{inner}<span>{n}</span></div>'
html=open('deck.tpl.html').read().replace('{{MAP}}',MAP)
html=re.sub(r'\{\{RUNES:(\w+)\}\}',lambda m:''.join(rune(c) for c in m.group(1)),html)
html=re.sub(r'\{\{STONE:(.):([^}]*)\}\}',lambda m:stone(m.group(1),m.group(2)),html)
open('deck.html','w').write(html)
