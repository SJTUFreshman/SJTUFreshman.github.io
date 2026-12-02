import {drawStreetMap} from './city-streets.mjs';

export async function liveStreets(frame, detailed, createCanvas, signal) {
    const fetchData=async url=>{
        for(let attempt=0;;attempt++){
            try {
                const timeout=AbortSignal.timeout(20000);
                const response=await fetch(url,{signal:signal ? AbortSignal.any([signal,timeout]) : timeout});
                if (!response.ok) throw Error('Street tiles HTTP '+response.status);
                return response;
            } catch(error) {
                if(attempt || signal?.aborted)throw error;
                await new Promise(resolve=>setTimeout(resolve,300));
            }
        }
    };
    const metadata=await (await fetchData('https://tiles.openfreemap.org/planet')).json();
    const tile=async key=>new Uint8Array(await (await fetchData(metadata.tiles[0].replace('{z}/{x}/{y}',key))).arrayBuffer());
    return drawStreetMap(frame,detailed,tile,createCanvas,signal);
}

if (typeof WorkerGlobalScope!=='undefined' && self instanceof WorkerGlobalScope) {
    self.onmessage=async ({data})=>{
        try {
            const canvas=await liveStreets(data.frame,data.detailed,(w,h)=>new OffscreenCanvas(w,h));
            self.postMessage({blob:await canvas.convertToBlob({type:'image/webp',quality:.92})});
        } catch(e) {self.postMessage({error:e.message});}
    };
}
