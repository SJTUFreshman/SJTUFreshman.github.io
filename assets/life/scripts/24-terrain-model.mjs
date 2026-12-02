// Demand-loaded real DEM mesh viewer. No framework, texture, or animation loop.
async function loadMesh(source) {
    if (source instanceof ArrayBuffer) return source;
    const response = await fetch(source);
    if (!response.ok) throw new Error(`Terrain mesh HTTP ${response.status}`);
    return response.arrayBuffer();
}
export async function mountTerrain(canvas, meshURL, { onProject = () => {}, onError = () => {}, settlements = null } = {}) {
    const bytes = await loadMesh(meshURL);
    const header = new DataView(bytes);
    if (header.getUint32(0, true) !== 0x314d5441) throw new Error('Invalid terrain mesh'); // ATM1
    const vertices = header.getUint32(4, true), indices = header.getUint32(8, true);
    if (!vertices || vertices > 65535 || !indices || 12 + vertices * 24 + indices * 2 !== bytes.byteLength) throw new Error('Invalid terrain mesh size');
    const positions = new Float32Array(bytes, 12, vertices * 3);
    const normals = new Float32Array(bytes, 12 + vertices * 12, vertices * 3);
    const triangles = new Uint16Array(bytes, 12 + vertices * 24, indices);
    canvas.dataset.vertices = String(vertices); canvas.dataset.triangles = String(indices / 3);
    const gl = canvas.getContext('webgl', { alpha: true, antialias: true, preserveDrawingBuffer: false });
    if (!gl) throw new Error('WebGL unavailable');
    const buffers = [], shaders = [];
    let disposed = false, lost = false;
    function compile(type, source) {
        const shader = gl.createShader(type); shaders.push(shader);
        gl.shaderSource(shader, source); gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
            const message = gl.getShaderInfoLog(shader); shaders.forEach(item => gl.deleteShader(item)); gl.deleteProgram(program);
            gl.getExtension('WEBGL_lose_context')?.loseContext(); throw new Error(message);
        }
        return shader;
    }
    const program = gl.createProgram();
    const vertex = compile(gl.VERTEX_SHADER, `
        attribute vec3 position; attribute vec3 normal;
        uniform mat3 rotation; uniform vec2 scale; uniform vec3 center; uniform float depthScale;
        uniform vec4 settlementTransform;
        varying vec3 litNormal; varying vec2 settlementUV; varying float surfaceNormal;
        void main() {
            vec3 p = rotation * position - center;
            gl_Position = vec4(p.xy * scale, -p.z * depthScale, 1.0);
            litNormal = rotation * normal;
            settlementUV = position.xy * settlementTransform.xy + settlementTransform.zw;
            surfaceNormal = normal.z;
        }`);
    const fragment = compile(gl.FRAGMENT_SHADER, `
        precision mediump float; varying vec3 litNormal; varying vec2 settlementUV; varying float surfaceNormal;
        uniform sampler2D settlementMask; uniform sampler2D streetInk; uniform float showSettlements; uniform float contextPass;
        void main() {
            if (contextPass > 0.5) {
                float coverage = texture2D(settlementMask,settlementUV).b;
                vec2 edge = min(settlementUV, 1.0-settlementUV);
                float alpha = coverage * smoothstep(0.0,0.12,min(edge.x,edge.y));
                if (alpha < 0.012) discard;
                gl_FragColor = vec4(vec3(0.997,0.994,0.982),alpha); return;
            }
            vec3 n = normalize(litNormal);
            float light = 0.64 + 0.36 * max(dot(n, normalize(vec3(-0.45, 0.65, 1.0))), 0.0);
            float inside = step(0.0, settlementUV.x) * step(settlementUV.x, 1.0) * step(0.0, settlementUV.y) * step(settlementUV.y, 1.0);
            vec2 mapped = texture2D(settlementMask, settlementUV).rg * inside * step(0.15, surfaceNormal);
            float ink = texture2D(streetInk, settlementUV).a * inside * step(0.15, surfaceNormal) * showSettlements;
            vec3 paper = mix(vec3(0.9333, 0.9176, 0.8784), vec3(0.192,0.294,0.29), ink);
            float stripes = smoothstep(0.69, 0.77, fract((gl_FragCoord.x + gl_FragCoord.y) / 10.0));
            paper = mix(paper, vec3(0.67,0.27,0.20), mapped.g * (0.07 + stripes * 0.67));
            gl_FragColor = vec4(paper * light, 1.0);
        }`);
    gl.attachShader(program, vertex); gl.attachShader(program, fragment); gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        const message = gl.getProgramInfoLog(program); shaders.forEach(item => gl.deleteShader(item)); gl.deleteProgram(program);
        gl.getExtension('WEBGL_lose_context')?.loseContext(); throw new Error(message);
    }
    gl.useProgram(program);
    function attribute(name, values) {
        const buffer = gl.createBuffer(); buffers.push(buffer); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        gl.bufferData(gl.ARRAY_BUFFER, values, gl.STATIC_DRAW);
        const location = gl.getAttribLocation(program, name);
        gl.enableVertexAttribArray(location); gl.vertexAttribPointer(location, 3, gl.FLOAT, false, 0, 0);
    }
    const hasContext = settlements?.context?.length && settlements.bounds;
    if (hasContext) {
        const [x0,y0,x1,y1] = settlements.bounds, span = Math.max(x1-x0,y1-y0)/2;
        const east=(settlements.width-(x0+x1)/2)/span, west=-(x0+x1)/2/span;
        const north=(y0+y1)/2/span, south=(north*span-settlements.height)/span;
        const extended = new Float32Array(positions.length+18), normal = new Float32Array(normals.length+18);
        extended.set(positions); normal.set(normals);
        extended.set([west,north,-.022,west,south,-.022,east,south,-.022,west,north,-.022,east,south,-.022,east,north,-.022],positions.length);
        attribute('position',extended); attribute('normal',normal);
    } else { attribute('position',positions); attribute('normal',normals); }
    const elements = gl.createBuffer(); buffers.push(elements); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, elements);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, triangles, gl.STATIC_DRAW);
    const rotationLocation = gl.getUniformLocation(program, 'rotation');
    const scaleLocation = gl.getUniformLocation(program, 'scale');
    const centerLocation = gl.getUniformLocation(program, 'center');
    const depthLocation = gl.getUniformLocation(program, 'depthScale');
    const settlementLocation = gl.getUniformLocation(program, 'showSettlements');
    const contextLocation = gl.getUniformLocation(program,'contextPass');
    const mask = document.createElement('canvas'); mask.width = mask.height = 1024;
    const paint = mask.getContext('2d');
    if (settlements?.bounds) {
        paint.scale(mask.width / settlements.width, mask.height / settlements.height);
        if (settlements.travelPath) {
            paint.globalCompositeOperation = 'lighter'; paint.fillStyle = '#0f0';
            if (settlements.travelPath === true) paint.fillRect(0,0,settlements.width,settlements.height);
            else paint.fill(new Path2D(settlements.travelPath), 'evenodd');
        }
        if (hasContext) {
            paint.globalCompositeOperation='lighter';paint.fillStyle='#00f';
            for (const [x,y,width,height,w,h,path] of settlements.context) {
                paint.save();paint.translate(x,y);paint.scale(width/w,height/h);
                paint.fill(new Path2D(path),'evenodd');paint.restore();
            }
        }
        const [x0, y0, x1, y1] = settlements.bounds, halfSpan = Math.max(x1 - x0, y1 - y0) / 2;
        gl.uniform4f(gl.getUniformLocation(program, 'settlementTransform'), halfSpan / settlements.width,
            -halfSpan / settlements.height, (x0 + x1) / 2 / settlements.width, (y0 + y1) / 2 / settlements.height);
    }
    const texture = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, mask);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.uniform1i(gl.getUniformLocation(program, 'settlementMask'), 0);
    const inkTexture=gl.createTexture();
    gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,inkTexture);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4));
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.uniform1i(gl.getUniformLocation(program,'streetInk'),1);
    let showSettlements = settlements?.visible !== false;
    gl.enable(gl.DEPTH_TEST); gl.clearColor(0, 0, 0, 0);
    let yaw = -0.12, pitch = -0.58, zoom = 1, dragging = null;
    let rotation = [], sx = .86, sy = 1;
    let center = [0, 0, 0];
    function draw() {
        if (disposed || lost || !canvas.isConnected) return;
        const rect = canvas.getBoundingClientRect(), ratio = Math.min(window.devicePixelRatio || 1, 2);
        if (!rect.width || !rect.height) return;
        const width = Math.round(rect.width * ratio), height = Math.round(rect.height * ratio);
        if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
        const c = Math.cos(yaw), s = Math.sin(yaw), a = Math.cos(pitch), b = Math.sin(pitch);
        rotation = [c, a * s, b * s, -s, a * c, b * c, 0, -b, a];
        const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
        for (let i = 0; i < positions.length; i += 3) {
            for (let axis = 0; axis < 3; axis++) {
                const value = rotation[axis] * positions[i] + rotation[axis + 3] * positions[i + 1] + rotation[axis + 6] * positions[i + 2];
                min[axis] = Math.min(min[axis], value); max[axis] = Math.max(max[axis], value);
            }
        }
        center = min.map((value, axis) => (value + max[axis]) / 2);
        // Fit the actual rotated surface, including mountain height, with a 10% margin.
        // User zoom may deliberately crop; reset always restores the complete model.
        sx = .9 * zoom / Math.max((max[0] - min[0]) / 2, (max[1] - min[1]) / 2 * width / height, .01);
        sy = sx * width / height;
        gl.viewport(0, 0, width, height); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.uniformMatrix3fv(rotationLocation, false, rotation); gl.uniform2f(scaleLocation, sx, sy);
        gl.uniform3fv(centerLocation, center); gl.uniform1f(depthLocation, 1 / Math.max(1, max[2] - min[2]));
        gl.uniform1f(settlementLocation, showSettlements ? 1 : 0);
        if (hasContext) {
            gl.uniform1f(contextLocation,1);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
            gl.depthMask(false);gl.drawArrays(gl.TRIANGLES,vertices,6);gl.depthMask(true);gl.disable(gl.BLEND);
            gl.uniform1f(contextLocation,0);
        }
        gl.drawElements(gl.TRIANGLES, indices, gl.UNSIGNED_SHORT, 0);
        canvas.dataset.rendered = 'true';
        canvas.dataset.rotation = `${yaw.toFixed(4)},${pitch.toFixed(4)},${zoom.toFixed(3)}`;
        onProject(project);
    }
    function project(point) {
        const [x, y, z = 0] = point;
        return [(1 + sx * (rotation[0] * x + rotation[3] * y + rotation[6] * z - center[0])) / 2,
            (1 - sy * (rotation[1] * x + rotation[4] * y + rotation[7] * z - center[1])) / 2];
    }
    function down(event) {
        if (event.button !== 0 || dragging) return;
        dragging = { id: event.pointerId, x: event.clientX, y: event.clientY };
        canvas.setPointerCapture(event.pointerId); canvas.focus({ preventScroll: true });
        canvas.classList.add('is-dragging');
    }
    function move(event) {
        if (!dragging || event.pointerId !== dragging.id) return;
        yaw += (event.clientX - dragging.x) * .008;
        pitch = Math.max(-1.25, Math.min(.1, pitch + (event.clientY - dragging.y) * .008));
        dragging.x = event.clientX; dragging.y = event.clientY; draw();
    }
    function up(event) {
        if (dragging?.id !== event.pointerId) return;
        if (canvas.hasPointerCapture(event.pointerId)) canvas.releasePointerCapture(event.pointerId);
        dragging = null; canvas.classList.remove('is-dragging');
    }
    function key(event) {
        const actions = { ArrowLeft: () => { yaw -= .12; }, ArrowRight: () => { yaw += .12; },
            ArrowUp: () => { pitch = Math.max(-1.25, pitch - .1); }, ArrowDown: () => { pitch = Math.min(.1, pitch + .1); },
            '+': () => { zoom = Math.min(1.7, zoom + .1); }, '=': () => { zoom = Math.min(1.7, zoom + .1); },
            '-': () => { zoom = Math.max(.6, zoom - .1); }, '0': reset, Home: reset };
        if (actions[event.key]) { event.preventDefault(); actions[event.key](); draw(); }
    }
    function reset() { yaw = -.12; pitch = -.58; zoom = 1; draw(); }
    function contextLost(event) { event.preventDefault(); lost = true; onError(new Error('WebGL context lost')); }
    canvas.addEventListener('pointerdown', down); canvas.addEventListener('pointermove', move);
    canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', up);
    canvas.addEventListener('lostpointercapture', up); canvas.addEventListener('keydown', key);
    canvas.addEventListener('webglcontextlost', contextLost);
    const observer = new ResizeObserver(draw); observer.observe(canvas);
    draw();
    function setStreetImage(image) {
        if (!image || disposed || lost) return;
        gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,inkTexture);
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
        draw();
    }
    return { reset, project, setStreetImage, setSettlements(visible) { showSettlements = visible; draw(); }, zoomBy(delta) { zoom = Math.max(.6, Math.min(1.7, zoom + delta)); draw(); }, dispose() {
        if (disposed) return; disposed = true; observer.disconnect();
        canvas.removeEventListener('pointerdown', down); canvas.removeEventListener('pointermove', move);
        canvas.removeEventListener('pointerup', up); canvas.removeEventListener('pointercancel', up);
        canvas.removeEventListener('lostpointercapture', up); canvas.removeEventListener('keydown', key);
        canvas.removeEventListener('webglcontextlost', contextLost);
        buffers.forEach(buffer => gl.deleteBuffer(buffer)); shaders.forEach(shader => gl.deleteShader(shader)); gl.deleteProgram(program); gl.deleteTexture(texture);
        gl.deleteTexture(inkTexture);gl.getExtension('WEBGL_lose_context')?.loseContext();
    } };
}
