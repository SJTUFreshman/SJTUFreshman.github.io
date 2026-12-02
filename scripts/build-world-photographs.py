"""Pack credited Commons thumbnails locally, grouped by geographic record."""
import concurrent.futures
import argparse
import hashlib
import io
import json
import re
import threading
import time

from PIL import Image, ImageOps
import requests

from world_atlas_sources import AGENT,CACHE,OUT,ROOT,read,write

LOCAL=CACHE/'thumbnails'
sessions=threading.local()


def thumbnail(photo):
    source=photo['source']
    target=LOCAL/(hashlib.sha256(source.encode()).hexdigest()[:24]+'.webp')
    if target.exists():return target
    session=getattr(sessions,'http',None)
    if session is None:sessions.http=session=requests.Session()
    url=photo['src']
    for attempt in range(3):
        try:
            response=session.get(url,headers=AGENT,timeout=(8,20))
            if response.status_code in (400,403,404,410):
                alternate=url.split('?')[0].replace('thumb.wikimedia.org','upload.wikimedia.org')
                if alternate==url:return None
                url=alternate;continue
            response.raise_for_status()
            with Image.open(io.BytesIO(response.content)) as original:
                image=ImageOps.exif_transpose(original).convert('RGB')
                image.thumbnail((440,360),Image.Resampling.LANCZOS)
                image.save(target,format='WebP',quality=76,method=3)
            return target
        except (requests.RequestException,OSError):
            if attempt<2:time.sleep(2**attempt)
    return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache-only',action='store_true')
    cache_only=parser.parse_args().cache_only
    LOCAL.mkdir(parents=True,exist_ok=True)
    known={}
    for entry in read(ROOT/'assets/maps/regions/content.json')['entries'].values():
        photo=entry.get('photo')
        if isinstance(photo,dict) and photo.get('source') and photo.get('src','').startswith('assets/'):
            known[photo['source']]=photo['src']
    books={p.name:read(p) for p in (OUT/'articles').glob('*.json')}
    for book in books.values():
        for item in book.values():
            p=item.get('photo') or {}
            if p.get('src','').startswith('assets/') and (ROOT/p['src']).is_file():
                known[p['source']]=p['src']
    photos={}
    for book in books.values():
        for article in book.values():
            p=article.get('photo')
            if p and not re.search(r'\.(?:jpe?g|webp)$',p['source'],re.I):
                article.pop('photo');continue
            if p and p['source'] not in known:photos[p['source']]=p
    files={}
    print('Local archive:',len(photos),'distinct photographs to check.',flush=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        futures={pool.submit(thumbnail,photo):key for key,photo in photos.items()}
        for i,future in enumerate(concurrent.futures.as_completed(futures),1):
            files[futures[future]]=future.result()
            if i%400==0:print('Thumbnails',i,'/',len(futures),flush=True)
    if cache_only:return
    for name,book in books.items():
        blob=bytearray();ranges={}
        for item in book.values():
            p=item.get('photo')
            if not p:continue
            key=p['source'];p.pop('packed',None)
            if key in known:p['src']=known[key];continue
            if files.get(key):
                if key not in ranges:
                    image=files[key].read_bytes();ranges[key]=[len(blob),len(image)];blob.extend(image)
                p['packed']=[name[:-5],*ranges[key]]
            else:item.pop('photo',None)
        if blob:(OUT/'images').mkdir(exist_ok=True);(OUT/'images'/(name[:-5]+'.wph')).write_bytes(blob)
        write(OUT/'articles'/name,book)
    print('Prepared',sum(bool(v) for v in files.values()),'unique local thumbnails; retained original credits and source links.',flush=True)


if __name__=='__main__':main()
