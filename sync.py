import json,os,time
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError

REPO=os.environ.get('GITHUB_REPOSITORY','ningnaa/ning-dst-download-stats')
API='https://api.github.com/repos/'+REPO
CATALOG='https://gitee.com/nigngng/ning-dont-starve-together-mods/raw/master/index.json'
TAG='download-receipts'
def fetch(url, data=None, content=None):
    headers={'User-Agent':'NingDST-download-stats','Accept':'application/vnd.github+json'}
    if url.startswith(('https://api.github.com/','https://uploads.github.com/')):
        headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    if content: headers['Content-Type']=content
    for attempt in range(4):
        try:
            with urlopen(Request(url,data,headers),timeout=25) as r: return json.load(r)
        except HTTPError as e:
            if attempt==3 or (e.code not in (429,500,502,503,504) and not e.headers.get('Retry-After')): raise
            time.sleep(max(1,min(60,int(e.headers.get('Retry-After',5)))))
def asset_name(mod_id):
    return sha256(mod_id.encode('utf8')).hexdigest()+'.txt'
def assets(release_id):
    result={}
    for page in range(1,12):
        batch=fetch(f'{API}/releases/{release_id}/assets?per_page=100&page={page}')
        result.update((a['name'],a['download_count']) for a in batch if a['state']=='uploaded')
        if len(batch)<100:return result
    raise ValueError('Incomplete Release asset list')
def main():
    catalog=fetch(CATALOG)
    ids={m['id'] for m in catalog['mods']}
    assert catalog['format']==1 and ids and len(ids)==len(catalog['mods'])
    try:
        release=fetch(API+'/releases/tags/'+TAG)
    except HTTPError as e:
        if e.code!=404:raise
        release=fetch(API+'/releases',json.dumps({'tag_name':TAG,'name':'Launcher download receipts',
            'body':'Machine-generated counters. This release contains no mod packages.','prerelease':True}).encode(),'application/json')
    known=assets(release['id'])
    missing=sorted({asset_name(i) for i in ids}-known.keys())
    print(f'{len(ids)} online mods; {len(missing)} receipts to create',flush=True)
    for n,name in enumerate(missing,1):
        try:
            a=fetch(release['upload_url'].split('{',1)[0]+'?name='+name,b'Ning DST launcher download receipt.\n','text/plain')
            known[name]=a['download_count']
        except HTTPError as e:
            if e.code!=422:raise
            known=assets(release['id'])
            if name not in known: raise
        if n%25==0 or n==len(missing): print(f'Prepared {n}/{len(missing)}',flush=True)
        time.sleep(1.25)
    p=Path('stats.json')
    old=json.loads(p.read_text(encoding='utf8'))
    downloads={i:max(old['downloads'].get(i,1),1+known[asset_name(i)]) for i in sorted(ids)}
    stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
    if downloads!=old['downloads'] or old['updatedAt'][:10]!=stamp[:10]:
        p.write_text(json.dumps({'format':1,'updatedAt':stamp,'downloads':downloads},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(f'Published snapshot input: {len(downloads)} entries',flush=True)
if __name__=='__main__':main()
