import {streetFrame} from './city-streets.mjs';

const directory='assets/maps/streets/';
let index;
function inWorker(frame,detailed,signal) {
    return new Promise((resolve,reject)=>{
        const worker=new Worker(new URL('./city-street-worker.mjs',import.meta.url),{type:'module'});
        function finish(fn,value){worker.terminate();signal.removeEventListener('abort',abort);fn(value);}
        function abort(){finish(reject,signal.reason);}
        worker.onmessage=({data})=>data.error ? finish(reject,Error(data.error)) : finish(resolve,data.blob);
        worker.onerror=event=>finish(reject,Error(event.message));
        signal.addEventListener('abort',abort,{once:true});
        if (signal.aborted) abort(); else worker.postMessage({frame,detailed});
    });
}
async function liveImage(view,detailed,signal) {
    const frame=streetFrame(view);
    if(typeof OffscreenCanvas!=='undefined' && typeof Worker!=='undefined')return inWorker(frame,detailed,signal);
    const {liveStreets}=await import('./city-street-worker.mjs');
    const canvas=await liveStreets(frame,detailed,(w,h)=>Object.assign(document.createElement('canvas'),{width:w,height:h}),signal);
    return new Promise((resolve,reject)=>canvas.toBlob(blob=>blob ? resolve(blob) : reject(Error('Empty map image')),'image/webp',.92));
}
async function savedOrLive(id,view,detailed,version,signal) {
    let cache;
    const key=new URL(directory+'render/'+encodeURIComponent(id)+'?v='+version,document.baseURI).href;
    try {
        cache=await globalThis.caches?.open('footprints-city-streets');
        const saved=await cache?.match(key);
        if(saved)return saved.blob();
    } catch {} // Private browsing can deny disk storage.
    signal.throwIfAborted();
    const blob=await liveImage(view,detailed,signal);
    if(cache && !signal.aborted){
        try {
            await cache.put(key,new Response(blob));
            const keys=await cache.keys();
            await Promise.all(keys.slice(0,Math.max(0,keys.length-24)).map(old=>cache.delete(old)));
        } catch {} // The freshly rendered plate is already available in memory.
    }
    return blob;
}
export async function streetImage(id,view,detailed,version,signal) {
    index ||= fetch(directory+'index.json?v='+version).then(r=>{
        if(!r.ok)throw Error('Street index HTTP '+r.status);
        return r.json();
    }).catch(e=>{index=null;throw e;});
    const published=await index.catch(()=>null);
    signal.throwIfAborted();
    const file=published?.files[id];
    const image=new Image();
    if(file){
        image.src=directory+file;
        try {await image.decode();return {image,release(){}};}catch{}
    }
    const blob=await savedOrLive(id,view,detailed,version,signal);
    signal.throwIfAborted();
    const url=URL.createObjectURL(blob);
    try {image.src=url;await image.decode();return {image,release:()=>URL.revokeObjectURL(url)};}
    catch(e){URL.revokeObjectURL(url);throw e;}
}

const words={
    en:['Streets & built-up land','Urban land','Local streets','Main roads','Loading streets…','Street map unavailable.','Retry','No mapped streets or built-up land in this view.'],
    'zh-CN':['街道与建成区','建设用地','街巷','主干道','正在载入街道…','街道图暂时无法载入。','重试','此范围内暂无已绘制的街道或建设用地。'],
    'zh-TW':['街道與建成區','建設用地','街巷','主幹道','正在載入街道…','街道圖暫時無法載入。','重試','此範圍內暫無已繪製的街道或建設用地。']
};
const svgNS='http://www.w3.org/2000/svg';
function html(tag,cls,text) {
    const element=document.createElement(tag);element.className=cls;element.textContent=text || '';return element;
}
export function mountStreetLayer(panel,group,view,id,version,language,onToggle,onImage) {
    const labels=words[language] || words.en, controller=new AbortController();
    const key=html('div','settlement-key street-key'), toggle=html('button','settlement-switch street-switch',labels[0]);
    toggle.type='button';toggle.setAttribute('aria-pressed','true');key.append(toggle);
    toggle.onclick=()=>{
        const visible=toggle.getAttribute('aria-pressed')!=='true';toggle.setAttribute('aria-pressed',String(visible));
        group.style.display=visible?'':'none';onToggle(visible);
    };
    for(const [i,type] of ['land','street','artery'].entries())key.append(html('span','street-swatch is-'+type,labels[i+1]));
    const note=html('div','settlement-explanation street-attribution');
    for(const [name,href] of [['OpenFreeMap','https://openfreemap.org/'],['© OpenMapTiles','https://openmaptiles.org/'],['© OpenStreetMap','https://www.openstreetmap.org/copyright']]){
        if(note.childNodes.length)note.append(' · ');
        const a=html('a','',name);a.href=href;a.target='_blank';a.rel='noopener noreferrer';note.append(a);
    }
    const status=html('span','street-status',labels[4]);status.setAttribute('role','status');note.prepend(status);
    const retry=html('button','street-retry',labels[6]);retry.type='button';retry.hidden=true;note.insertBefore(retry,status.nextSibling);
    panel.querySelector('.admin-model-stage').after(key,note);
    const parts=[];
    function addPart(plate,name,parent,box) {
        const layer=document.createElementNS(svgNS,'svg');
        for(const [k,v] of Object.entries({x:box?.x||0,y:box?.y||0,width:box?.width||plate.width,height:box?.height||plate.height,
            viewBox:`0 0 ${plate.width} ${plate.height}`,preserveAspectRatio:'none'}))layer.setAttribute(k,v);
        const image=document.createElementNS(svgNS,'image');image.setAttribute('width',plate.width);image.setAttribute('height',plate.height);
        image.setAttribute('preserveAspectRatio','none');image.setAttribute('class','city-street-ink');layer.append(image);parent.append(layer);
        parts.push({plate,name,image});
        for(const inset of plate.insets || [])addPart(inset,name+'/'+inset.id,layer,inset.frame);
    }
    addPart(view,id,group);
    async function load() {
        retry.hidden=true;status.textContent=labels[4];group.dataset.state='loading';
        const results=await Promise.allSettled(parts.filter(part=>!part.ready).map(async part=>{
            const asset=await streetImage(part.name,part.plate,id.endsWith('/urban')||id.startsWith('world/SGP/'),version,controller.signal);
            if(controller.signal.aborted){asset.release();return;}
            part.ready=true;part.asset=asset;
            part.image.setAttribute('href',asset.image.src);onImage(part.plate.mesh?.file,asset.image);
            const sample=document.createElement('canvas');sample.width=256;sample.height=192;
            const ctx=sample.getContext('2d',{willReadFrequently:true});ctx.drawImage(asset.image,0,0,256,192);
            part.hasInk=ctx.getImageData(0,0,256,192).data.some((v,i)=>i%4===3 && v>0);
        }));
        if(controller.signal.aborted)return;
        const failed=results.some(r=>r.status==='rejected');
        const empty=!failed && !parts.some(part=>part.hasInk);
        group.dataset.state=failed?'error':'ready';status.textContent=failed?labels[5]:empty?labels[7]:'';
        toggle.disabled=empty;
        retry.hidden=!failed;
    }
    retry.onclick=load;load();
    return {imageFor:file=>parts.find(part=>part.plate.mesh?.file===file)?.asset?.image,
        dispose(){controller.abort();for(const part of parts)part.asset?.release();}};
}
