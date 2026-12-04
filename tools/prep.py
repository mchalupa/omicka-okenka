import json,sys,math,random
d=json.load(open(sys.argv[1]));r=json.load(open(sys.argv[2]))
S,N,W,E=49.155,49.183,16.428,16.466
lat0=(S+N)/2; kx=111320*math.cos(math.radians(lat0)); ky=111200
def P(g): return (round((g['lon']-W)*kx,1), round((N-g['lat'])*ky,1))
WID=round((E-W)*kx); HEI=round((N-S)*ky)
def clip(poly):
  def c(pts,inside,inter):
    out=[]
    for i in range(len(pts)):
      a=pts[i-1];b=pts[i]
      if inside(b):
        if not inside(a): out.append(inter(a,b))
        out.append(b)
      elif inside(a): out.append(inter(a,b))
    return out
  def ix(x):
    return lambda a,b:(x,a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0]))
  def iy(y):
    return lambda a,b:(a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1]),y)
  p=poly
  for ins,it in [(lambda q:q[0]>=-20,ix(-20)),(lambda q:q[0]<=WID+20,ix(WID+20)),(lambda q:q[1]>=-20,iy(-20)),(lambda q:q[1]<=HEI+20,iy(HEI+20))]:
    if not p: return []
    p=c(p,ins,it)
  return p
def dp(pts,eps):
  if len(pts)<3: return pts
  a,b=pts[0],pts[-1];dx,dy=b[0]-a[0],b[1]-a[1];L=math.hypot(dx,dy) or 1e-9
  mi,md=0,0
  for i in range(1,len(pts)-1):
    p=pts[i];dd=abs(dy*p[0]-dx*p[1]+b[0]*a[1]-b[1]*a[0])/L if L>1e-9 else math.hypot(p[0]-a[0],p[1]-a[1])
    if dd>md: mi,md=i,dd
  if md>eps: return dp(pts[:mi+1],eps)[:-1]+dp(pts[mi:],eps)
  return [a,b]
def flat(pts): return [int(round(v)) for p in pts for v in p]
def inb(pts): return any(-50<=x<=WID+50 and -50<=y<=HEI+50 for x,y in pts)
out={'w':WID,'h':HEI,'b':[],'land':{},'hw':{},'water':[],'stream':[],'rail':[],'labels':[]}
def area(p): return sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))/2
def cen(p):
  return (sum(x for x,y in p)/len(p), sum(y for x,y in p)/len(p))
LANDMAP={'farmland':'farm','forest':'forest','meadow':'meadow','grass':'grass','grassland':'meadow','scrub':'scrub','orchard':'orchard','allotments':'allot','garden':'garden','cemetery':'cem','quarry':'quarry','recreation_ground':'rec','pitch':'pitch','practice_pitch':'pitch','playground':'play','residential':'res','industrial':'ind','brownfield':'ind','garages':'ind','wetland':'wet','railway':'ind','nature_reserve':None}
named={}
for e in d['elements']+r['elements']:
  t=e.get('tags',{})
  if e['type']=='node': continue
  pts=[P(g) for g in e['geometry']]
  if not inb(pts): continue
  closed=len(pts)>3 and pts[0]==pts[-1]
  if 'building' in t and closed:
    p=dp(pts[:-1]+[pts[0]],0.4)[:-1]
    kind='church' if t.get('amenity')=='place_of_worship' else ('barn' if t['building'] in('barn','garage','industrial','warehouse') else 'h')
    out['b'].append([kind]+flat(p)); continue
  if t.get('railway')=='rail':
    out['rail'].append(flat(dp(pts,1))); continue
  if t.get('railway')=='platform':
    out['hw'].setdefault('platform',[]).append(flat(pts)); continue
  if 'highway' in t:
    k=t['highway']; k={'tertiary':'main','residential':'res','service':'svc','track':'track','path':'path','footway':'path','steps':'path'}.get(k)
    if k:
      out['hw'].setdefault(k,[]).append(flat(dp(pts,0.8)))
      if t.get('name'): named.setdefault(t['name'],[]).append(pts)
    continue
  if 'waterway' in t and t['waterway'] in('stream','drain','ditch','river'):
    out['stream'].append(flat(dp(pts,1))); continue
  if t.get('natural')=='water' and closed:
    out['water'].append(flat(dp(clip(pts[:-1]),0.8))); continue
  lk=t.get('landuse') or t.get('leisure') or t.get('natural')
  cat=LANDMAP.get(lk)
  if cat and closed:
    p=dp(clip(pts[:-1]),1.2)
    if len(p)>=3: out['land'].setdefault(cat,[]).append(flat(p))
# street labels: longest segment per name
for nm,ws in named.items():
  best=None
  for pts in ws:
    for i in range(1,len(pts)):
      a,b=pts[i-1],pts[i];L=math.hypot(b[0]-a[0],b[1]-a[1])
      if not best or L>best[0]: best=(L,a,b)
  L,a,b=best
  if L<60: 
    # fall back: midpoint of the longest way
    pts=max(ws,key=len);i=len(pts)//2;a,b=pts[i-1],pts[i]
  ang=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
  if ang>90: ang-=180
  if ang<-90: ang+=180
  out['labels'].append([nm,int((a[0]+b[0])/2),int((a[1]+b[1])/2),int(ang)])
# trees inside forest polygons
def pip(x,y,p):
  c=False
  for i in range(len(p)):
    x1,y1=p[i-1];x2,y2=p[i]
    if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: c=not c
  return c
rnd=random.Random(7);trees=[]
for f in out['land'].get('forest',[])+out['land'].get('scrub',[])+out['land'].get('orchard',[]):
  p=list(zip(f[0::2],f[1::2]))
  xs=[q[0] for q in p];ys=[q[1] for q in p]
  step=26
  y=min(ys)
  while y<max(ys):
    x=min(xs)
    while x<max(xs):
      tx=x+rnd.uniform(-9,9);ty=y+rnd.uniform(-9,9)
      if 0<tx<WID and 0<ty<HEI and pip(tx,ty,p): trees.append([int(tx),int(ty),rnd.randint(9,15)])
      x+=step
    y+=step*0.8
out['trees']=sorted(trees,key=lambda t:t[1])
# landmarks
def node(lat,lon): return P({'lat':lat,'lon':lon})
def wayc(pred):
  for e in d['elements']:
    if e['type']=='way' and pred(e.get('tags',{})):
      p=[P(g) for g in e['geometry']][:-1];return cen(p)
POIS=[
 ('church','Kostel sv. Jakuba','The village church, dedicated to St James.',wayc(lambda t:t.get('amenity')=='place_of_worship')),
 ('hall','Obecní úřad','The municipal office, where the village is run from.',node(49.1684956,16.4499191)),
 ('pub','Hospoda Womická','A pub in the middle of the village.',node(49.1701059,16.451504)),
 ('pub','Sokolovna','The Sokol hall, with its pub.',node(49.1718626,16.4538012)),
 ('shop','Obchod Enapo','The village grocery shop.',node(49.1700972,16.4510417)),
 ('school','Mateřská škola','The village nursery school.',node(49.1684916,16.4507215)),
 ('fire','Hasičská zbrojnice','The volunteer fire brigade station.',node(49.168397,16.4531212)),
 ('cross','Hřbitov','The village cemetery.',wayc(lambda t:t.get('landuse')=='cemetery')),
 ('train','Zastávka Omice','The railway halt on line 240, Brno to Jihlava.',node(49.1610745,16.446772)),
 ('pub','Občerstvení U přejezdu','A snack bar right by the level crossing.',node(49.1634101,16.4448373)),
 ('ball','Tenisové kurty','The tennis courts by the sports ground.',wayc(lambda t:t.get('sport')=='tennis')),
 ('play','Dětské hřiště','The playground near the church.',wayc(lambda t:t.get('leisure')=='playground')),
 ('pond','Velký rybník','The largest of the ponds west of the village.',node(49.16761,16.44017)),
 ('pond','Nádrž','A small reservoir on the north side of the village.',node(49.17262,16.45272)),
 ('rock','Lom Hutira','The stone quarry south of the railway.',wayc(lambda t:t.get('name')=='Hutira-Omice')),
]
out['poi']=[[k,n,ds,int(c[0]),int(c[1])] for k,n,ds,c in POIS]
for k,n,ds,c in POIS: print(n,int(c[0]),int(c[1]))
print('size',WID,HEI,{k:len(v) for k,v in out['land'].items()},{k:len(v) for k,v in out['hw'].items()},len(out['b']),len(trees))
json.dump(out,open(sys.argv[3],'w'),separators=(',',':'),ensure_ascii=False)
