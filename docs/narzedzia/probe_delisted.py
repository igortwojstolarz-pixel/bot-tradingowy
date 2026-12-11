import json,time,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
now=int(time.time()*1000)
cur={x['symbol'] for x in json.load(open('/tmp/spot_usdt.json'))}
def get(u):
    for a in range(3):
        try: return json.load(urllib.request.urlopen(u,timeout=25))
        except urllib.error.HTTPError as e:
            if e.code==400: return {'code':'400'}
            time.sleep(0.6*(a+1))
        except Exception: time.sleep(0.6*(a+1))
    return None
def probe(sym):
    j=get("https://api.bitget.com/api/v2/spot/market/history-candles?"+urllib.parse.urlencode({'symbol':sym,'granularity':'1day','endTime':now,'limit':2}))
    ok=bool(j and j.get('code')=='00000' and j.get('data'))
    last=j['data'][-1] if ok else None
    return sym,ok,last
ann="""KOR NERO DMC DRIFT RVV DOG SWEAT ICX PUMPBTC GAIB RTX NEIROETH SPON DGC REX OMG SWGT FUSE MAS PRIME MINT PAWS WELL APU CRETA GSWIFT MEMEFI PEPECOIN PIRATE VR OIK BRIC EARNM PPT ISLAND BSW BOSS COREUM NC SKYAI ALPHA BADGER XPR OAS MCADE SCR ULTI ANLOG NAVX PONKE SUP AVAAI ORAI MAVIA POKT MAT XEM ELX RACA TEL OORT CYC MDT THINK VOXEL FIS ACA SD VELODROME YFI BNT HOT SFP GNO LQTY UMA BAND CELR SLP CVX AUDIO ILV NEXO FLUX ONE PUNDIX PROM RPL ID BANANA PHB SWARMS VFY BDXN ESPORTS PENGUIN DEGEN IOTX SYN MTL D BLUM THQ WSDM GST BTG MICE DIMO DEVVE BSTR ANI IAG MVL""".split()
A=[a+'USDT' for a in ann]
res=list(ThreadPoolExecutor(6).map(probe,A))
inlist=[s for s,ok,l in res if s in cur]
have=[s for s,ok,l in res if ok and s not in cur]
nodata=[s for s,ok,l in res if not ok and s not in cur]
print("ogłoszenia:",len(A),"nadal na liście:",len(inlist),"wycofane z historią:",len(have),"wycofane bez historii:",len(nodata))
print("z historią:",have[:60]); print("bez historii:",nodata[:60])
# kandydaci z listy coinów
c=json.load(urllib.request.urlopen("https://api.bitget.com/api/v2/spot/public/coins",timeout=30))['data']
cand=sorted({x['coin']+'USDT' for x in c if x.get('areaCoin')!='yes'} - cur)
print("kandydaci (areaCoin != yes, brak na liście):",len(cand))
json.dump(cand,open('/tmp/cand.json','w'))
