// A country owns its vector boundaries, field notes and a small book of independently sampled DEM grids.
const W = 800, H = 640;
const pending = new Map();
const photoURLs = new Map();
const photoRangeProbe = new Map();
async function readPhotoRange(url,offset,size) {
    const response=await fetch(url,{headers:{Range:`bytes=${offset}-${offset+size-1}`}});
    if (!response.ok) throw new Error('Photograph HTTP '+response.status);
    const content=await response.arrayBuffer();
    if (response.status===206) return content;
    pending.set(url,Promise.resolve(content));
    return content.slice(offset,offset+size);
}
export async function worldPhoto([code,offset,size],version) {
    const key=[code,offset,size,version].join(':');
    if (photoURLs.has(key))return photoURLs.get(key);
    const url=`assets/maps/world-atlas/images/${code}.wph?v=${version}`;
    const promise=(async()=>{
        let bytes;
        // Other photographs on the opening spread share the first range probe.
        // A static host can legitimately return the entire country pack with 200.
        const probe = photoRangeProbe.get(url);
        if (probe) await probe;
        if(pending.has(url))bytes=(await pending.get(url)).slice(offset,offset+size);
        else {
            const request = readPhotoRange(url,offset,size);
            if (!probe) photoRangeProbe.set(url,request.then(()=>true,()=>photoRangeProbe.delete(url)));
            bytes=await request;
        }
        if(bytes.byteLength!==size)throw new Error('Incomplete atlas photograph');
        return URL.createObjectURL(new Blob([bytes],{type:'image/webp'}));
    })().catch(e=>{photoURLs.delete(key);throw e;});
    photoURLs.set(key,promise);
    if(photoURLs.size>180){
        const oldest=photoURLs.keys().next().value;photoURLs.get(oldest).then(url=>URL.revokeObjectURL(url),()=>{});photoURLs.delete(oldest);
    }
    return promise;
}
function fetchOnce(url, binary = false) {
    if (!pending.has(url)) pending.set(url, fetch(url).then(response => {
        if (!response.ok) throw new Error('World atlas HTTP ' + response.status);
        return binary ? response.arrayBuffer() : response.json();
    }).catch(error => { pending.delete(url); throw error; }));
    return pending.get(url);
}
function labels(en, cn, tw = cn) { return { en, 'zh-CN': cn, 'zh-TW': tw }; }
const sources = [
    {name:'NOAA ETOPO 2022',url:'https://www.ncei.noaa.gov/products/etopo-global-relief-model'},
    {name:'Natural Earth',url:'https://www.naturalearthdata.com/'},
    {name:'GeoNames · CC BY 4.0',url:'https://www.geonames.org/'},
    {name:'UNESCO World Heritage List',url:'https://whc.unesco.org/en/list/'}
];
const builtCredits = [{name:'GHSL 2020 · European Commission JRC',url:'https://human-settlement.emergency.copernicus.eu/ghs_buS2023.php'}];
async function bookFor(code, version) {
    if (!/^(?:[A-Z0-9]{3}|gaza|west-bank)$/.test(code)) throw new Error('Unknown world map unit');
    const url = file => `assets/maps/world-atlas/${file}?v=${version}`;
    const [book, articles, packed] = await Promise.all([
        fetchOnce(url('countries/'+code+'.json')),fetchOnce(url('articles/'+code+'.json')),fetchOnce(url('countries/'+code+'.wgd'),true)
    ]);
    return {book,articles,packed};
}
function articleFor(data,key,raw) {
    const info = data.articles[key] || {};
    return {...raw,...info,wikiKey:'world:'+data.book.code+'/'+key,label:info.title||raw.title,title:info.title||raw.title};
}
function listed(data,points) {
    return Object.entries(points).map(([id,point]) => ({...articleFor(data,id,data.book.places[id]),id,point}))
        .filter(p=>p.photo?.src);
}

async function relief(data, frame, showRegionalSettlements=true) {
    const [offset,size,nx,ny]=frame.grid;
    const stream = new Blob([data.packed.slice(offset,offset+size)]).stream().pipeThrough(new DecompressionStream('deflate'));
    const bytes=await new Response(stream).arrayBuffer(), count=nx*ny;
    if(bytes.byteLength!==count*3)throw new Error('Invalid world elevation grid');
    const z=new Int16Array(bytes,0,count), flags=new Uint8Array(bytes,count*2,count);
    const canvas=document.createElement('canvas');canvas.width=nx;canvas.height=ny;
    const ctx=canvas.getContext('2d'), pixels=ctx.createImageData(nx,ny);
    const built=[];
    const slopeScale=Math.max(2,frame.metresPerPixel*W/nx*.36);
    for(let row=0;row<ny;row++){
        let run=-1;
        for(let col=0;col<=nx;col++){
            const i=row*nx+col, valid=col<nx && (flags[i]&1);
            if(valid){
                const nearby=(n)=>n>=0 && n<count && flags[n]&1 ? z[n] : z[i];
                const dx=(nearby(i+1)-nearby(i-1))/slopeScale, dy=(nearby(i+nx)-nearby(i-nx))/slopeScale;
                const light=Math.max(-72,Math.min(27,(-dx+.78*dy)*25));
                pixels.data.set([231+light,228+light,215+light,255],i*4);
            }
            if(showRegionalSettlements && valid && (flags[i]&2)){if(run<0)run=col;}
            else if(run>=0){
                const x=run*W/nx,y=row*H/ny,w=(col-run)*W/nx,h=H/ny;
                built.push(`M${x.toFixed(2)},${y.toFixed(2)}h${w.toFixed(2)}v${h.toFixed(2)}h-${w.toFixed(2)}Z`);run=-1;
            }
        }
    }
    ctx.putImageData(pixels,0,0);
    const drawing=document.createElement('canvas');drawing.width=W;drawing.height=H;
    const paint=drawing.getContext('2d');
    paint.clip(new Path2D(frame.outline),'evenodd');
    paint.fillStyle='#e6e2d7';paint.fillRect(0,0,W,H);paint.imageSmoothingQuality='high';paint.drawImage(canvas,0,0,W,H);
    return {z,flags,nx,ny,image:drawing.toDataURL('image/png'), built:{paths:built.length?[built.join('')]:[],width:W,height:H,credits:builtCredits}};
}
function meshFor(grid, frame, places, id) {
    const {nx,ny,z,flags}=grid;
    const positions=[],normals=[],indices=[],vertices=new Map();
    let floor=32767,peak=-32768;
    z.forEach((v,i)=>{if(flags[i]&1){floor=Math.min(floor,v);peak=Math.max(peak,v);}});
    const scale=Math.min(12/(frame.metresPerPixel*W),.48/Math.max(1,peak-floor));
    const corner=(x,y)=>{
        const key=y*(nx+1)+x;if(vertices.has(key))return vertices.get(key);
        let elevation=0,count=0;
        for(const iy of [y-1,y])for(const ix of [x-1,x]){
            if(ix<0||iy<0||ix>=nx||iy>=ny)continue;
            const k=iy*nx+ix;if(flags[k]&1){elevation+=z[k];count++;}
        }
        const index=positions.length/3;vertices.set(key,index);
        positions.push(x/nx*2-1,(1-y/ny*2)*H/W,((count?elevation/count:floor)-floor)*scale);
        normals.push(0,0,0);return index;
    };
    function face(a,b,c){
        indices.push(a,b,c);
        const ax=positions[b*3]-positions[a*3],ay=positions[b*3+1]-positions[a*3+1],az=positions[b*3+2]-positions[a*3+2];
        const bx=positions[c*3]-positions[a*3],by=positions[c*3+1]-positions[a*3+1],bz=positions[c*3+2]-positions[a*3+2];
        for(const i of [a,b,c]){normals[3*i]+=ay*bz-az*by;normals[3*i+1]+=az*bx-ax*bz;normals[3*i+2]+=ax*by-ay*bx;}
    }
    function wall(a,b) {
        const first=positions.length/3;
        for(const index of [a,b,b,a]){positions.push(...positions.slice(index*3,index*3+3));normals.push(0,0,0);}
        positions[(first+2)*3+2]=positions[(first+3)*3+2]=-.017;
        face(first,first+1,first+2);face(first,first+2,first+3);
    }
    for(let y=0;y<ny;y++)for(let x=0;x<nx;x++){
        const i=y*nx+x;if(!(flags[i]&1))continue;
        const a=corner(x,y),b=corner(x+1,y),c=corner(x+1,y+1),d=corner(x,y+1);
        face(a,d,c);face(a,c,b);
        if(y===0||!(flags[i-nx]&1))wall(a,b);
        if(x===nx-1||!(flags[i+1]&1))wall(b,c);
        if(y===ny-1||!(flags[i+nx]&1))wall(c,d);
        if(x===0||!(flags[i-1]&1))wall(d,a);
    }
    for(let i=0;i<normals.length;i+=3){
        const n=Math.hypot(normals[i],normals[i+1],normals[i+2])||1;
        normals[i]/=n;normals[i+1]/=n;normals[i+2]/=n;
    }
    const verticesCount=positions.length/3;
    const bytes=new ArrayBuffer(12+positions.length*8+indices.length*2);
    new Uint32Array(bytes,0,3).set([0x314d5441,verticesCount,indices.length]);
    new Float32Array(bytes,12,positions.length).set(positions);
    new Float32Array(bytes,12+positions.length*4,positions.length).set(normals);
    new Uint16Array(bytes,12+positions.length*8).set(indices);
    const points={};
    for(const p of places){
        const [x,y]=p.point;
        const i=Math.min(ny-1,Math.floor(y/H*ny))*nx+Math.min(nx-1,Math.floor(x/W*nx));
        points[p.id]=[x/W*2-1,(1-y/H*2)*H/W,(z[i]-floor)*scale];
    }
    return {file:id,bytes,pixel_bounds:[0,0,W,H],points};
}
export async function worldRegion(key,version) {
    const [code,requested='@']=key.replace(/^world:/,'').split('/'), data=await bookFor(code,version);
    const {book}=data;
    if (code==='SGP')return {standaloneUnit:{id:'SGP',title:book.title,worldKey:'SGP/SGP'}};
    const id=book.regions[requested]?requested:'@',frame=book.regions[id], grid=await relief(data,frame);
    const members=Object.entries(frame.children).map(([k,path])=>{
        if(book.regions[k])return {id:k,wikiKey:'world:'+code+'/'+k,title:book.regions[k].title,path,
            explore:{map:'world',worldId:code+'/'+k,region:{id:k},view:'overview'}};
        const unit=articleFor(data,k,book.units[k]);
        return {...unit,id:k,path,worldKey:code+'/'+k,administrative:true};
    });
    const article=id==='@'?articleFor(data,'@',book):{};
    const places=listed(data,frame.points);
    const localMark=book.travel?.regions?.[id];
    const mark=book.restricted || localMark?.path;
    const record={...article,id:'world:'+code+'/'+id,title:article.title||frame.title,width:W,height:H,image:grid.image,outline:frame.outline,
        hierarchyId:'world:'+code+(id==='@'?'':'/'+id),hierarchyLevel:'area',mode:'world',visited:false,
        wikiKey:'world:'+code+'/'+id, context:frame.context?[[0,0,W,H,W,H,frame.context]]:[],
        settlements:grid.built,subregions:members,places,photo:places[0]?.photo||article.photo,credits:sources,
        restrictedPath:mark===true?frame.outline:mark};
    if(book.units[requested])record.initialUnit={...articleFor(data,requested,book.units[requested]),id:requested,worldKey:code+'/'+requested,administrative:true};
    return record;
}
export async function worldAdministrative(key,version) {
    const [code,id]=key.split('/'),data=await bookFor(code,version),unit=data.book.units[id];
    if(!unit)throw new Error('Unknown world administrative area');
    const entry=articleFor(data,id,unit);
    const center=unit.focus?articleFor(data,unit.focus,data.book.places[unit.focus]):null;
    const focusLabel=center?.title||labels('Local terrain','局部地形');
    const views={};
    const mark=data.book.restricted?(data.book.travel?.code||code):data.book.travel?.units?.[id];
    const full=typeof mark==='string';
    for(const type of ['whole','urban']){
        const frame=unit[type],grid=await relief(data,frame,false),places=listed(data,frame.points);
        views[type]={width:W,height:H,bounds:frame.bounds,title:type==='whole'?entry.title:focusLabel,image:grid.image,outline:frame.outline,places,
            context:frame.context?[[0,0,W,H,W,H,frame.context]]:[],
            restrictedPath:full?frame.outline:mark?.[type],fullyRestricted:full,mesh:meshFor(grid,frame,places,'world:'+key+'/'+type)};
    }
    if (code==='SGP') {
        entry.wikiKey='world:SGP/@';
        views.whole.title=labels('Entire city-state','全国','全國');
        views.urban.title=labels('Central Singapore','中心城区','中心城區');
    }
    const credits=code==='SGP' ? [{name:'Terrain Tiles · Terrarium',url:'https://registry.opendata.aws/terrain-tiles/'},
        {name:'URA · geoBoundaries Singapore',url:'https://www.geoboundaries.org/api/current/gbOpen/SGP/ADM0/'},...sources.slice(2)] : sources;
    return {...entry,id,views,streetKey:'world/'+key,credits,photo:entry.photo||views.whole.places[0]?.photo,
        urbanFocus:{kind:center?'principal-settlement':'island-detail',label:focusLabel,
            definition:center?labels('The close-up is centred on '+center.title.en+'.','局部图以'+center.title['zh-CN']+'为中心。','局部圖以'+center.title['zh-TW']+'為中心。'):
              labels('No principal town is recorded here; this view shows local terrain.','此地没有已收录的主城区，局部图展示当地地形。','此地沒有已收錄的主城區，局部圖展示當地地形。')}};
}
