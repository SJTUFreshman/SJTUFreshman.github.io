// Node 22+ with @napi-rs/canvas and sharp. Bake the same cartography used by the live vector reader.
// Default: local visits and Singapore. --all also archives all other administrative views.
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
import {drawStreetMap,streetFrame,streetTiles} from '../assets/life/scripts/city-streets.mjs';

const require=createRequire(import.meta.url);
const {createCanvas,Path2D}=require(process.env.ATLAS_CANVAS_MODULE || '@napi-rs/canvas');
const sharp=require(process.env.ATLAS_SHARP_MODULE || 'sharp');
globalThis.Path2D=Path2D;
const root=fileURLToPath(new URL('../',import.meta.url));
const directory=path.join(root,'assets/maps/streets');
const cache=process.env.ATLAS_TILE_CACHE || path.join(root,'.render-work/street-tiles');
const read=async name=>JSON.parse(await fs.readFile(name,'utf8'));
const template=process.env.ATLAS_TILE_TEMPLATE || (await (await fetch('https://tiles.openfreemap.org/planet')).json()).tiles[0];
const edition=template.split('/').at(-4);
const active=new Map();
async function tile(key) {
    if(active.has(key))return active.get(key);
    const request=(async()=>{
        const file=path.join(cache,edition,key+'.pbf');
        try {return await fs.readFile(file);} catch(e){if(e.code!=='ENOENT') throw e;}
        const url=template.replace('{z}/{x}/{y}',key);
        let last;
        for(let i=0;i<4;i++){
            try {
                const r=await fetch(url,{signal:AbortSignal.timeout(30000)});
                if(!r.ok)throw Error(key+' HTTP '+r.status);
                const bytes=Buffer.from(await r.arrayBuffer());
                await fs.mkdir(path.dirname(file),{recursive:true});await fs.writeFile(file+'.part',bytes);await fs.rename(file+'.part',file);
                return bytes;
            }catch(e){last=e;await new Promise(r=>setTimeout(r,350*2**i));}
        }
        throw last;
    })();
    active.set(key,request);
    try{return await request;}finally{active.delete(key);}
}
await fs.mkdir(directory,{recursive:true});
const all=process.argv.includes('--all'), views=[];
const add=(id,view,kind)=>{
    views.push({id,view,kind});
    for(const inset of view.insets || [])add(id+'/'+inset.id,inset,kind);
};
for(const file of await fs.readdir(path.join(root,'assets/maps/administrative'))){
    if(!file.endsWith('.json'))continue;
    const unit=await read(path.join(root,'assets/maps/administrative',file));
    if(unit.views && (all || unit.visited))for(const [kind,v] of Object.entries(unit.views))add('local/'+unit.id+'/'+kind,v,kind);
}
for(const file of await fs.readdir(path.join(root,'assets/maps/world-atlas/countries'))){
    if(!file.endsWith('.json') || (!all && file!=='SGP.json'))continue;
    const book=await read(path.join(root,'assets/maps/world-atlas/countries',file));
    for(const [id,unit] of Object.entries(book.units)) for(const kind of ['whole','urban']){
        add('world/'+book.code+'/'+id+'/'+kind,{...unit[kind],width:800,height:640},kind);
    }
}
const detail=({id,kind})=>kind==='urban' || id.startsWith('world/SGP/');
if(process.argv.includes('--plan')){
    const tiles=new Set(views.flatMap(v=>streetTiles(streetFrame(v.view),detail(v)).map(t=>t.key)));
    console.log(JSON.stringify({template,tiles:[...tiles]}));
    process.exit(0);
}
const files={}, start=Date.now();let next=0, done=0;
async function bake(){
    while(next<views.length){
        const {id,view,kind}=views[next++];
        const canvas=await drawStreetMap(streetFrame(view),detail({id,kind}),tile,createCanvas);
        // The artwork has one ink colour. Quantizing only its coverage avoids storing
        // the many near-identical RGB values produced by unpremultiplication.
        const {width,height}=canvas;
        const rgba=canvas.getContext('2d').getImageData(0,0,width,height).data;
        for(let i=0;i<rgba.length;i+=4){
            rgba[i]=49;rgba[i+1]=75;rgba[i+2]=74;rgba[i+3]=Math.round(rgba[i+3]/17)*17;
        }
        const pixels=await sharp(Buffer.from(rgba.buffer),{raw:{width,height,channels:4}}).webp({lossless:true,effort:5}).toBuffer();
        const hash=createHash('sha256').update(pixels).digest('hex').slice(0,14);
        const dest=hash+'.webp';await fs.writeFile(path.join(directory,dest),pixels);files[id]=dest;
        if(++done%8===0 || done===views.length)console.log(done+'/'+views.length,Math.round((Date.now()-start)/1000)+' s');
    }
}
await Promise.all(Array.from({length:3},bake));
const indexFile=path.join(directory,'index.json');
let previous={};
try {previous=(await read(indexFile)).files;}catch(e){if(e.code!=='ENOENT')throw e;}
await fs.writeFile(indexFile+'.next',JSON.stringify({source:template,files:Object.fromEntries(Object.entries(files).sort())})+'\n');
await fs.rename(indexFile+'.next',indexFile);
const keep=new Set(Object.values(files));
for(const old of new Set(Object.values(previous))){
    if(!keep.has(old) && /^[a-f0-9]{14}\.webp$/.test(old))await fs.rm(path.join(directory,old),{force:true});
}
