import {readTile} from '../vendor/street-vector.mjs';

const rad = Math.PI / 180;
const limit = 85.0511287798;
const tileY = (latitude, n) => n * (1 - Math.asinh(Math.tan(Math.max(-limit, Math.min(limit, latitude)) * rad)) / Math.PI) / 2;
const latitudeAt = (y, n) => Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) / rad;

// Local relief plates use equidistant cylindrical metres. Their geographic_bounds
// describe the land, while extent_m includes the camera padding and off-centre crops.
export function streetFrame(view) {
    let bounds = view.bounds;
    if (!bounds) {
        const crs = Object.fromEntries((view.projection || '').split(/\s+/).map(token => token.slice(1).split('=')));
        if (crs.proj !== 'eqc' || !view.extent_m) throw Error('Missing street map projection');
        const [west,south,east,north] = view.extent_m;
        const ky = Number(crs.R || 6378137) * rad, kx = ky * Math.cos(Number(crs.lat_ts || 0) * rad);
        const lon = Number(crs.lon_0 || 0), lat = Number(crs.lat_0 || 0);
        bounds = [lon + west/kx, lat + south/ky, lon + east/kx, lat + north/ky];
    }
    return {bounds, width:view.width || 1280, height:view.height || 1000, outline:view.main_outline || view.outline,
        cutouts:view.main_outline ? [] : view.inset_frames || []};
}

export function streetTiles(frame, detailed = false) {
    const [west,south,east,north] = frame.bounds;
    if (south >= limit || north <= -limit) return [];
    let z = Math.min(14, Math.max(2, Math.round(Math.log2((detailed ? 6 : 4) * 360 / (east-west)))));
    for (;;) {
        const n = 2 ** z, x0 = Math.floor((west+180)/360*n), x1 = Math.ceil((east+180)/360*n)-1;
        const y0 = Math.max(0,Math.floor(tileY(north,n))), y1 = Math.min(n-1,Math.ceil(tileY(south,n))-1);
        if ((x1-x0+1)*(y1-y0+1) <= (detailed ? 64 : 32) || z <= 2) {
            const tiles = [];
            for (let y=y0;y<=y1;y++) for (let x=x0;x<=x1;x++)
                tiles.push({z,x,y,key:[z,((x%n)+n)%n,y].join('/')});
            return tiles;
        }
        z--;
    }
}

const roadClasses = {
    motorway:'artery', trunk:'artery', primary:'artery', secondary:'collector', tertiary:'collector',
    minor:'street', residential:'street', unclassified:'street', living_street:'street', service:'lane', pedestrian:'lane'
};
const urbanLand = new Set(['residential','commercial','retail','industrial']);
const strokes = {lane:[.48,.36],street:[.78,.56],collector:[1.2,.76],artery:[1.8,.94]};

// Project original vector vertices into this plate. Clipping each tile also removes
// the buffered duplicates at tile edges. Land use and roads share the DEM coordinates.
export function paintTile(ctx, frame, position, bytes) {
    if (!bytes.byteLength) return;
    const {z,x,y}=position, n=2**z, [west,south,east,north]=frame.bounds;
    const dx=frame.width/(east-west), dy=frame.height/(north-south);
    const left=(x/n*360-180-west)*dx, right=((x+1)/n*360-180-west)*dx;
    const top=(north-latitudeAt(y,n))*dy, bottom=(north-latitudeAt(y+1,n))*dy;
    const tile = readTile(bytes), paths = {};
    function collect(layerName, classify) {
        const layer=tile.layers[layerName];
        if (!layer) return;
        const scale=(right-left)/layer.extent, rows=new Map();
        for (let i=0;i<layer.length;i++) {
            const f=layer.feature(i), kind=classify(f.properties, f.type);
            if (!kind) continue;
            const path=paths[kind] ||= new Path2D();
            for (const line of f.loadGeometry()) {
                for (let j=0;j<line.length;j++) {
                    const p=line[j];
                    let py=rows.get(p.y);
                    if (py===undefined) {
                        py=(north-latitudeAt(y+p.y/layer.extent,n))*dy;
                        rows.set(p.y,py);
                    }
                    if (j===0) path.moveTo(left+p.x*scale,py);
                    else path.lineTo(left+p.x*scale,py);
                }
                if (f.type===3) path.closePath();
            }
        }
    }
    collect('landuse',(p,t)=>t===3 && urbanLand.has(p.class) && 'land');
    if (z>=13) collect('building',(_,t)=>t===3 && 'building');
    collect('water',(_,t)=>t===3 && 'water');
    collect('transportation',(p,t)=>t===2 && p.brunnel!=='tunnel' && (z>=13 || roadClasses[p.class]!=='lane') && roadClasses[p.class]);
    ctx.save(); ctx.beginPath();ctx.rect(left,top,right-left,bottom-top);ctx.clip();
    ctx.fillStyle=ctx.strokeStyle='#314b4a';
    for (const [kind,opacity] of [['land',.15],['building',.31]]) {
        if (paths[kind]) {ctx.globalAlpha=opacity;ctx.fill(paths[kind]);}
    }
    if (paths.water) {
        ctx.globalCompositeOperation='destination-out';ctx.globalAlpha=1;ctx.fill(paths.water);
        ctx.globalCompositeOperation='source-over';
    }
    ctx.lineJoin=ctx.lineCap='round';
    for (const [kind,[width,opacity]] of Object.entries(strokes)) {
        if (!paths[kind]) continue;
        ctx.globalAlpha=opacity;ctx.lineWidth=width*frame.width/1000;ctx.stroke(paths[kind]);
    }
    ctx.restore();
}

export async function drawStreetMap(frame, detailed, getTile, createCanvas, signal) {
    const canvas=createCanvas(1536,Math.round(1536*frame.height/frame.width));
    const ctx=canvas.getContext('2d');
    ctx.scale(canvas.width/frame.width,canvas.height/frame.height);
    ctx.clip(new Path2D(frame.outline),'evenodd');
    if (frame.cutouts?.length) {
        const mask=new Path2D();mask.rect(0,0,frame.width,frame.height);
        for(const box of frame.cutouts) mask.rect(box.x,box.y,box.width,box.height);
        ctx.clip(mask,'evenodd');
    }
    const tiles=streetTiles(frame,detailed);
    const received=new Map();
    let next=0,nextPaint=0;
    async function draw() {
        while (next<tiles.length) {
            signal?.throwIfAborted();
            const index=next++, bytes=await getTile(tiles[index].key,signal);
            signal?.throwIfAborted();
            received.set(index,bytes);
            // Buffered features can meet on a partially covered edge pixel.
            // Paint in geographic order regardless of network completion order.
            while(received.has(nextPaint)){
                paintTile(ctx,frame,tiles[nextPaint],received.get(nextPaint));
                received.delete(nextPaint++);
            }
        }
    }
    await Promise.all(Array.from({length:Math.min(5,tiles.length)},draw));
    return canvas;
}
