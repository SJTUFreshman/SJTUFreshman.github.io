(function () {
    'use strict';

    // 维护指南：tools/relief-atlas/ADDING-FOOTPRINTS.md；这里是显示层，不是到访/行程数据的编辑入口。
    // 新城市改 site_content.json 的 visited_china；新路线改 scripts/prepare-footprint-routes.py 再生成、打包。
    // 城市或路线重新打包后，同步修改此版本、life.html 中脚本的 atlas= 及全部 Life 资源的共享 v=。
    const ATLAS_VERSION = '20261202-local-travel-2';
    const ATLAS_URL = `assets/maps/relief/atlas-preview.json?v=${ATLAS_VERSION}`;
    const MAP_DEFINITIONS = [
        {
            id: 'china',
            defaultView: 'cultural',
            maxScale: 3,
            keys: ['china'],
            title: { en: 'China', 'zh-CN': '中国', 'zh-TW': '中國' },
            views: {
                overview: { en: 'By province', 'zh-CN': '按省查看', 'zh-TW': '按省查看' },
                cultural: { en: 'Cultural regions', 'zh-CN': '文化区', 'zh-TW': '文化區' },
                detail: { en: 'Cities and routes', 'zh-CN': '城市与路线', 'zh-TW': '城市與路線' }
            },
            label: {
                en: 'Cities and routes visited in China',
                'zh-CN': '中国到访城市与足迹线路',
                'zh-TW': '中國到訪城市與足跡路線'
            }
        },
        {
            id: 'east-asia',
            maxScale: 2,
            keys: ['east_asia', 'east-asia', 'eastAsia'],
            title: { en: 'East Asia', 'zh-CN': '东亚', 'zh-TW': '東亞' },
            views: {
                overview: { en: 'Cultural regions', 'zh-CN': '文化地区', 'zh-TW': '文化地區' },
                detail: { en: 'Detailed regions', 'zh-CN': '细分地区', 'zh-TW': '細分地區' }
            },
            label: {
                en: 'Visited places in East Asia',
                'zh-CN': '东亚到访地点',
                'zh-TW': '東亞到訪地點'
            }
        },
        {
            id: 'euro-usa',
            maxScale: 2,
            keys: ['euro_usa', 'europe_usa', 'euro-usa', 'euroUsa'],
            title: { en: 'Europe + USA', 'zh-CN': '欧美', 'zh-TW': '歐美' },
            views: {
                overview: { en: 'By country', 'zh-CN': '按国家查看', 'zh-TW': '按國家查看' },
                detail: { en: 'Detailed regions', 'zh-CN': '细分地区', 'zh-TW': '細分地區' }
            },
            label: {
                en: 'Visited places in Europe and the United States',
                'zh-CN': '欧美到访地点',
                'zh-TW': '歐美到訪地點'
            }
        },
        {
            id: 'world', keys: ['world'], maxScale: 16,
            title: { en: 'World', 'zh-CN': '世界', 'zh-TW': '世界' },
            views: {
                overview: { en: 'Cultural regions', 'zh-CN': '文化地区', 'zh-TW': '文化地區' },
                detail: { en: 'Administrative areas', 'zh-CN': '行政区', 'zh-TW': '行政區' }
            },
            label: { en: 'Worldwide footprints', 'zh-CN': '世界足迹', 'zh-TW': '世界足跡' }
        }
    ];

    const copy = {
        en: {
            zoomIn: 'Zoom in', zoomOut: 'Zoom out', reset: 'Reset map',
            expand: 'View large map', close: 'Close large map', maximum: 'Maximum zoom',
            unavailable: 'Map unavailable', mapLoading: 'Loading map', fullLoading: 'Loading high-resolution map',
            retry: 'Retry', controls: 'Map controls', route: 'Footprint route',
            rail: 'Rail journey', road: 'Road journey',
            currentView: 'Current view', switchTo: 'Switch to',
            overviewUnavailable: 'Regional map unavailable. You can still switch to the detailed map.',
            culturalUnavailable: 'Cultural map unavailable. You can still switch to another map view.',
            hint: 'Ctrl + scroll or pinch to zoom · drag to explore · double-click to zoom',
            keyboard: 'Arrow keys to pan, plus and minus to zoom, 0 to reset.'
        },
        'zh-CN': {
            zoomIn: '放大地图', zoomOut: '缩小地图', reset: '重置地图',
            expand: '查看大图', close: '关闭大图', maximum: '最大缩放',
            unavailable: '地图暂不可用', mapLoading: '正在加载地图', fullLoading: '正在加载高清地图',
            retry: '重新加载', controls: '地图控制', route: '足迹线路',
            rail: '铁路旅程', road: '自驾旅程',
            currentView: '当前视图', switchTo: '切换为',
            overviewUnavailable: '地区地图加载失败，仍可切换至细分地图。',
            culturalUnavailable: '文化区地图加载失败，仍可切换至其他视图。',
            hint: 'Ctrl + 滚轮或双指缩放 · 拖动查看 · 双击放大',
            keyboard: '方向键平移，加减键缩放，0 重置。'
        },
        'zh-TW': {
            zoomIn: '放大地圖', zoomOut: '縮小地圖', reset: '重置地圖',
            expand: '查看大圖', close: '關閉大圖', maximum: '最大縮放',
            unavailable: '地圖暫不可用', mapLoading: '正在載入地圖', fullLoading: '正在載入高清地圖',
            retry: '重新載入', controls: '地圖控制', route: '足跡路線',
            rail: '鐵路旅程', road: '自駕旅程',
            currentView: '目前視圖', switchTo: '切換為',
            overviewUnavailable: '地區地圖載入失敗，仍可切換至細分地圖。',
            culturalUnavailable: '文化區地圖載入失敗，仍可切換至其他視圖。',
            hint: 'Ctrl + 滾輪或雙指縮放 · 拖動查看 · 雙擊放大',
            keyboard: '方向鍵平移，加減鍵縮放，0 重設。'
        }
    };

    let atlasPromise = null;
    let atlas = null;
    let root = null;
    let currentLanguage = 'en';
    let mapInstanceSerial = 0;
    const instances = new Map();
    const imageLoads = new Map();
    const detailLoads = new Map();
    const hitLoads = new Map();

    function isRestricted(item) { return Boolean(item?.restricted); }
    // A travel status controls the map's ink, never access to its geography.
    // Restricted destinations retain their warning while remaining readable.
    function canExplore(item) { return Boolean(item?.id); }

    function openRegion(definition, item, view, trigger) {
        if (!canExplore(item)) return;
        window.footprintsRegions?.open({ map: definition.id, region: { ...item, label: placeLabel(item) }, hierarchyId: item.root, view, language: currentLanguage, trigger });
    }

    function restrictionLabel() {
        return { en: 'Avoid · personal travel map', 'zh-CN': '个人旅行地图 · 避访', 'zh-TW': '個人旅行地圖 · 避訪' }[currentLanguage] || 'Personal travel map';
    }

    function travelKeyLabel() {
        return localized({en:'Why places are marked','zh-CN':'查看避访依据','zh-TW':'查看避訪依據'});
    }

    let policyModule;
    async function showTravelPolicy(codes, trigger) {
        const module = await import(`./atlas-travel-policy.mjs?v=${ATLAS_VERSION}`);
        policyModule = module;
        module.show(codes, currentLanguage, trigger, ATLAS_VERSION);
    }

    function addTravelOverlay(stage, map, definition) {
        if (!map.travel_mask) return;
        const overlay = document.createElement('div');
        overlay.className = 'footprints-travel-overlay';
        overlay.setAttribute('aria-hidden', 'true');
        overlay.style.maskImage = `url("${imageUrl(map.travel_mask)}")`;
        stage.append(overlay);
        // A fixed-size locator keeps subpixel islands and enclaves visible at card scale.
        for (const point of Object.values(map.travel_points || {})) {
            const dot = document.createElement('i');
            dot.className = 'footprints-travel-locator';
            dot.setAttribute('aria-hidden', 'true');
            dot.style.left = `${100 * point[0] / map.width}%`;
            dot.style.top = `${100 * point[1] / map.height}%`;
            stage.append(dot);
        }
        if (!map.gaza_point) return;
        // At world scale the coastal strip is smaller than a tap. Its offshore
        // symbol points to the true location and leaves the West Bank selectable.
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'footprints-travel-pin';
        button.dataset.travelPin = 'gaza';
        button.style.left = `${map.gaza_point[0] / map.width * 100}%`;
        button.style.top = `${map.gaza_point[1] / map.height * 100}%`;
        button.setAttribute('aria-haspopup','dialog');
        const item = { id: 'gaza', root: 'world:gaza', restricted: 'closed' };
        button.title = button.ariaLabel = `${nameOf(item)} · ${restrictionLabel()}`;
        button.addEventListener('click', event => {
            event.stopPropagation(); openRegion(definition, item, 'overview', button);
        });
        stage.append(button);
    }

    function mainMapClip(defs, map, id) {
        if (!map.insets?.length) return null;
        // Insets have their own geography. Hide mainland outlines and hit areas
        // underneath their frames, including Japan's small Pacific islands.
        const clipId = `footprints-${id}-mainland`;
        const clip = svgElement('clipPath', { id: clipId, clipPathUnits: 'userSpaceOnUse' });
        const rectangle = (x, y, w, h) => `M${x},${y}h${w}v${h}h${-w}Z`;
        const path = rectangle(0, 0, map.width, map.height) + map.insets.map(({ frame }) =>
            rectangle(frame.x, frame.y, frame.width, frame.height)).join('');
        clip.append(svgElement('path', { d: path, 'clip-rule': 'evenodd' }));
        defs.append(clip);
        return `url(#${clipId})`;
    }

    function terrainMask(defs, id, width, height) {
        // Paint each visited area independently. Browser clipPath unions can
        // drop entire neighbours when complex coastlines touch after rounding.
        const mask = svgElement('mask', { id, x: 0, y: 0, width, height,
            maskUnits: 'userSpaceOnUse', maskContentUnits: 'userSpaceOnUse', 'mask-type': 'alpha', fill: 'white' });
        defs.append(mask);
        return mask;
    }

    function tooltipFor(box) {
        const tip = document.createElement('div');
        tip.className = 'footprints-region-tip';
        tip.setAttribute('role', 'status');
        box.append(tip);
        let current = null;
        function show(item = current) {
            current = item;
            tip.hidden = !item;
            tip.textContent = item ? `${nameOf(item)}${isRestricted(item) ? ' · ' + restrictionLabel() : ''}` : '';
            tip.classList.toggle('is-restricted', Boolean(item && isRestricted(item)));
        }
        return show;
    }

    function interactionRegions(regions, replacements = []) {
        if (!replacements.length) return regions;
        const replaced = new Set(replacements.flatMap(region => region.replaces));
        return [...regions.filter(region => !replaced.has(region.id)), ...replacements];
    }

    function loadHits(file) {
        const url = imageUrl(file);
        if (!hitLoads.has(url)) hitLoads.set(url, fetch(url).then(response => {
            if (!response.ok) throw new Error('Map boundaries unavailable');
            return response.json();
        }).catch(error => { hitLoads.delete(url); throw error; }));
        return hitLoads.get(url);
    }
    function attachPreviewHits(instance) {
        if (!instance.map.hit_file || instance.hitPending || instance.hitSvg) return;
        instance.hitPending = true;
        loadHits(instance.map.hit_file).then(data => {
            if (!instance.box.isConnected) return;
            const svg = svgElement('svg', { class: 'footprints-map-svg footprints-preview-hits', viewBox: `0 0 ${instance.map.width} ${instance.map.height}` });
            svg.append(svgElement('defs'));
            const mainlandClip = mainMapClip(svg.querySelector('defs'), instance.map, `preview-${instance.definition.id}`);
            const tip = tooltipFor(instance.box);
            const appendHits = (layer, items, view) => {
                items.forEach(item => {
                    const hit = svgElement('path', { d: item.boundary_path || item.path, class: 'footprints-preview-hit', tabindex: 0,
                        role: 'button', 'data-region-id': item.id, 'vector-effect': 'non-scaling-stroke', 'fill-rule': 'evenodd' });
                    hit._region = item;
                    if (item.root) hit.dataset.territory = item.root;
                    hit.setAttribute('aria-disabled', String(!canExplore(item)));
                    if (canExplore(item)) hit.setAttribute('aria-haspopup', 'dialog');
                    if (isRestricted(item)) {
                        hit.classList.add('is-restricted');
                    }
                    hit.addEventListener('pointerenter', () => tip(item));
                    hit.addEventListener('pointerleave', () => { if (document.activeElement !== hit) tip(null); });
                    hit.addEventListener('focus', () => tip(item));
                    hit.addEventListener('blur', () => tip(null));
                    hit.addEventListener('click', event => { event.stopPropagation(); tip(item); openRegion(instance.definition, item, view || instance.view, hit); });
                    hit.addEventListener('keydown', event => {
                        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.stopPropagation(); openRegion(instance.definition, item, view || instance.view, hit); }
                    });
                    layer.append(hit);
                });
            };
            const addView = (view, items) => {
                const layer = svgElement('g', { 'data-hit-view': view });
                if (mainlandClip) layer.setAttribute('clip-path', mainlandClip);
                if (view === 'detail') {
                    const ids = new Set(items.map(item => item.id));
                    appendHits(layer, interactionRegions(data.views.overview || [], data.territories?.overview).filter(region => !ids.has(region.id)), 'overview');
                }
                appendHits(layer, interactionRegions(items, data.territories?.[view]), view);
                svg.append(layer);
            };
            Object.entries(data.views).forEach(([view,items]) => addView(view,items));
            const pending = new Set();
            (data.insets || []).forEach(inset => {
                const frame = inset.frame;
                if (!frame || !inset.width || !inset.height) return;
                const width = Math.min(frame.width - 32, (frame.height - 116) * inset.width / inset.height);
                const height = width * inset.height / inset.width;
                const layer = svgElement('svg', {
                    x: frame.x + (frame.width - width) / 2,
                    y: frame.y + 100 + (frame.height - 116 - height) / 2,
                    width, height, viewBox: `0 0 ${inset.width} ${inset.height}`,
                    'data-inset-id': inset.id, overflow: 'hidden'
                });
                appendHits(layer, inset.regions || [], null);
                svg.append(layer);
            });
            instance.hitSvg = svg;
            instance.updateHitView = () => {
                tip(null);
                const view = instance.view, file = data.view_files?.[view];
                if (file && !data.views[view] && !pending.has(view)) {
                    pending.add(view);
                    loadHits(file).then(items => {
                        if (!instance.box.isConnected) return;
                        data.views[view] = items; addView(view,items);
                        instance.updateHitLanguage(); instance.updateHitView();
                        delete instance.box.dataset.hitError;
                    }).catch(() => { instance.box.dataset.hitError = 'true'; }).finally(() => pending.delete(view));
                }
                svg.querySelectorAll('[data-hit-view]').forEach(layer => { layer.style.display = layer.dataset.hitView === instance.view ? '' : 'none'; });
            };
            instance.updateHitLanguage = () => {
                svg.querySelectorAll('[data-region-id]').forEach(hit => hit.setAttribute('aria-label', `${nameOf(hit._region)}${isRestricted(hit._region) ? ' · ' + restrictionLabel() : ''}`));
                tip();
            };
            instance.stage.append(svg);
            instance.updateHitView();
            instance.updateHitLanguage();
            instance.updateTransform();
        }).catch(() => { instance.box.dataset.hitError = 'true'; }).finally(() => { instance.hitPending = false; });
    }

    function loadImage(url) {
        if (!imageLoads.has(url)) {
            const promise = new Promise((resolve, reject) => {
                const image = new Image();
                image.decoding = 'async';
                // Cache readiness, not a detached decoded 6000px Image for the lifetime of the page.
                image.onload = () => image.decode().then(() => resolve(), reject);
                image.onerror = () => reject(new Error(`Map image unavailable: ${url}`));
                image.src = url;
            }).catch(error => {
                imageLoads.delete(url);
                throw error;
            });
            imageLoads.set(url, promise);
        }
        return imageLoads.get(url);
    }

    function currentCopy() {
        return copy[currentLanguage] || copy.en;
    }

    function mapDefinition(id) {
        return MAP_DEFINITIONS.find(definition => definition.id === id) || MAP_DEFINITIONS[0];
    }

    function mapData(definition) {
        if (!atlas?.maps) return null;
        return definition.keys.map(key => atlas.maps[key]).find(Boolean) || null;
    }

    function localized(value) {
        if (value && typeof value === 'object' && !Array.isArray(value)) {
            return value[currentLanguage] || value.en || value['zh-CN'] || value['zh-TW'] || Object.values(value)[0] || '';
        }
        return value == null ? '' : String(value);
    }

    function placeLabel(item) {
        return atlas?.placeNames?.[item?.id] || item?.label || item?.title || item?.name || item?.id;
    }

    function nameOf(item) { return localized(placeLabel(item)); }

    function normaliseId(value) {
        return String(value ?? '').trim().toLowerCase().replace(/[\s_]+/g, '-');
    }

    function geometryPath(geometry) {
        if (!geometry) return '';
        if (typeof geometry === 'string') return geometry;
        if (geometry.type === 'Feature' && geometry.geometry) return geometryPath(geometry.geometry);
        if (geometry.d) return String(geometry.d);
        const coordinates = geometry.coordinates || geometry.points || geometry.path || geometry.paths;
        if (!Array.isArray(coordinates)) return '';
        const rings = geometry.type === 'MultiPolygon'
            ? coordinates.flat(1)
            : geometry.type === 'Polygon'
                ? coordinates
                : [coordinates];
        return rings.map(ring => {
            if (!Array.isArray(ring) || ring.length < 2) return '';
            const points = ring.map(point => Array.isArray(point) ? point : [point.x, point.y]);
            if (!points.every(point => Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1])))) return '';
            return `M ${points.map(point => `${Number(point[0])} ${Number(point[1])}`).join(' L ')} Z`;
        }).filter(Boolean).join(' ');
    }

    function centerOf(item, path) {
        const center = item?.center || item?.centroid || item?.point;
        if (Array.isArray(center) && center.length >= 2) return [Number(center[0]), Number(center[1])];
        if (center && Number.isFinite(Number(center.x)) && Number.isFinite(Number(center.y))) {
            return [Number(center.x), Number(center.y)];
        }
        const values = path?.match(/-?\d+(?:\.\d+)?/g)?.map(Number) || [];
        if (values.length < 2) return [0, 0];
        let totalX = 0;
        let totalY = 0;
        let count = 0;
        for (let index = 0; index + 1 < values.length; index += 2) {
            totalX += values[index];
            totalY += values[index + 1];
            count += 1;
        }
        return count ? [totalX / count, totalY / count] : [0, 0];
    }

    function svgElement(name, attributes = {}) {
        const element = document.createElementNS('http://www.w3.org/2000/svg', name);
        Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, String(value)));
        return element;
    }

    function imageUrl(image) {
        if (!image) return '';
        if (/^(?:data:|https?:|\/)/i.test(image)) return image;
        const source = image.startsWith('assets/') ? image : `assets/maps/relief/${image}`;
        return `${source}?v=${ATLAS_VERSION}`;
    }

    function loadingStatus(key = 'mapLoading') {
        const status = document.createElement('div');
        status.className = 'footprints-map-status is-visible is-loading';
        status.setAttribute('role', 'status');
        status.dataset.atlasCopy = key;
        status.textContent = currentCopy()[key];
        return status;
    }

    function setStatus(box, status, loading, failed, full = false) {
        box.classList.toggle('is-map-loading', loading);
        box.classList.toggle('is-map-error', failed);
        box.setAttribute('aria-busy', String(loading));
        status.classList.toggle('is-visible', loading || failed);
        status.classList.toggle('is-loading', loading);
        status.dataset.atlasCopy = failed ? 'unavailable' : full ? 'fullLoading' : 'mapLoading';
        status.textContent = currentCopy()[status.dataset.atlasCopy];
    }

    function replaceLegacyMarkup(target) {
        const list = target.matches('.maps-list') ? target : target.querySelector('.maps-list') || target;
        list.classList.add('footprints-atlas-list');
        list.replaceChildren();
        MAP_DEFINITIONS.forEach((definition, index) => {
            const card = document.createElement('article');
            card.className = 'map-card footprints-map-card';
            card.dataset.atlasCard = definition.id;
            const heading = document.createElement('div');
            heading.className = 'map-card-title';
            const number = document.createElement('span');
            number.className = 'footprints-map-number';
            number.textContent = `0${index + 1}`;
            const title = document.createElement('h3');
            title.dataset.atlasTitle = definition.id;
            heading.append(number, title);
            const mapBox = document.createElement('div');
            mapBox.id = `${definition.id}Map`;
            mapBox.className = 'map-box footprints-map-box footprints-map-shell is-map-loading';
            mapBox.style.aspectRatio = definition.id === 'world' ? '2 / 1' : definition.id === 'euro-usa' ? '8000 / 2827' : definition.id === 'china' ? '6000 / 5024' : '6000 / 4770';
            mapBox.setAttribute('aria-busy', 'true');
            mapBox.append(loadingStatus());
            title.textContent = localized(definition.title);
            card.append(heading, mapBox);
            const attribution = document.createElement('div');
            attribution.className = 'footprints-map-attribution';
            if (definition.id !== 'china') {
                const key = document.createElement('button');
                key.type = 'button'; key.setAttribute('aria-haspopup', 'dialog');
                key.className = 'footprints-travel-key'; key.textContent = travelKeyLabel();
                key.addEventListener('click', () => showTravelPolicy([], key)); attribution.append(key);
            }
            [
                ['© OpenStreetMap contributors', 'https://www.openstreetmap.org/copyright'],
                ['Natural Earth', 'https://www.naturalearthdata.com/'],
                definition.id === 'world' ? ['NOAA ETOPO 2022', 'https://www.ncei.noaa.gov/products/etopo-global-relief-model'] : ['Terrain Tiles', 'https://registry.opendata.aws/terrain-tiles/']
            ].forEach(([label, href], index) => {
                if (index) attribution.append(' · ');
                const link = document.createElement('a');
                link.textContent = label;
                link.href = href;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                attribution.append(link);
            });
            card.append(attribution);
            list.append(card);
        });
        return list;
    }

    function controlsFor(instance) {
        const controls = document.createElement('div');
        controls.className = 'footprints-map-controls';
        controls.setAttribute('role', 'group');
        controls.setAttribute('aria-label', currentCopy().controls);
        const labels = currentCopy();
        [
            ['zoom-out', '−', labels.zoomOut],
            ['zoom-in', '+', labels.zoomIn],
            ['reset', '↺', labels.reset],
            ['maximum', `${instance.maxScale * 100}%`, labels.maximum]
        ].forEach(([action, text, label]) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = `footprints-map-control footprints-map-control-${action}`;
            button.dataset.mapAction = action;
            button.textContent = text;
            button.setAttribute('aria-label', label);
            button.title = label;
            button.addEventListener('click', event => {
                event.preventDefault();
                event.stopPropagation();
                if (action === 'zoom-in') instance.zoomBy(1.4);
                if (action === 'zoom-out') instance.zoomBy(1 / 1.4);
                if (action === 'reset') instance.resetView();
                if (action === 'maximum') instance.zoomTo(instance.maxScale);
            });
            controls.append(button);
        });
        const zoom = document.createElement('output');
        zoom.className = 'footprints-map-zoom';
        zoom.setAttribute('aria-live', 'off');
        controls.insertBefore(zoom, controls.querySelector('[data-map-action="reset"]'));
        return controls;
    }

    function viewToggleFor(instance) {
        if (instance.viewOrder.length > 2) {
            const select = document.createElement('select');
            select.className = 'footprints-map-view-toggle footprints-map-view-select';
            select.dataset.mapAction = 'select-view';
            select.setAttribute('aria-controls', instance.box.id);
            select.addEventListener('change', event => {
                event.stopPropagation();
                instance.setView(select.value);
            });
            instance.viewButtons.add(select);
            instance.updateViewButtons();
            return select;
        }
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'footprints-map-view-toggle';
        button.dataset.mapAction = 'toggle-view';
        button.setAttribute('aria-controls', instance.box.id);
        button.addEventListener('click', event => {
            event.preventDefault();
            event.stopPropagation();
            const currentIndex = Math.max(0, instance.viewOrder.indexOf(instance.view));
            instance.setView(instance.viewOrder[(currentIndex + 1) % instance.viewOrder.length]);
        });
        instance.viewButtons.add(button);
        instance.updateViewButtons();
        return button;
    }

    function updateViewButtons(instance) {
        const { definition, box, svg, viewport } = instance;
        const currentIndex = Math.max(0, instance.viewOrder.indexOf(instance.view));
        const nextView = instance.viewOrder[(currentIndex + 1) % instance.viewOrder.length];
        const label = localized(definition.views[nextView]);
        const currentLabel = localized(definition.views[instance.view]);
        const mapLabel = `${localized(definition.title)} · ${currentLabel}`;
        box.setAttribute('aria-label', mapLabel);
        svg?.setAttribute('aria-label', mapLabel);
        viewport.setAttribute('aria-label', instance.viewer ? `${mapLabel}. ${currentCopy().keyboard}` : mapLabel);
        instance.viewButtons.forEach(button => {
            if (button.tagName === 'SELECT') {
                button.replaceChildren(...instance.viewOrder.map(view => {
                    const option = document.createElement('option');
                    option.value = view;
                    option.textContent = localized(definition.views[view]);
                    option.selected = view === instance.view;
                    return option;
                }));
                button.setAttribute('aria-label', localized(definition.title) + ': ' + currentLabel);
                button.title = button.getAttribute('aria-label');
            } else {
                button.textContent = label;
                button.setAttribute('aria-label', `${currentCopy().switchTo}: ${label}. ${currentCopy().currentView}: ${currentLabel}`);
                button.setAttribute('aria-pressed', String(instance.view === 'detail'));
                button.title = button.getAttribute('aria-label');
            }
            button.hidden = instance.viewOrder.length < 2;
        });
    }

    function loadDetailedMap(map) {
        const url = imageUrl(map.data_file);
        if (!detailLoads.has(url)) {
            detailLoads.set(url, fetch(url, { credentials: 'same-origin' }).then(response => {
                if (!response.ok) throw new Error(`Map HTTP ${response.status}`);
                return response.json();
            }).catch(error => { detailLoads.delete(url); throw error; }));
        }
        return detailLoads.get(url);
    }

    function createPreviewInstance(definition, map, box) {
        box.replaceChildren();
        box.classList.add('is-map-preview');
        box.style.aspectRatio = `${map.width} / ${map.height}`;
        box.style.backgroundColor = map.display_background;
        box.dataset.mapResolution = 'preview';
        box.setAttribute('role', 'region');
        const viewport = document.createElement('div');
        viewport.className = 'footprints-map-viewport';
        const stage = document.createElement('div');
        stage.className = 'footprints-map-stage';
        const image = document.createElement('img');
        image.className = 'footprints-map-terrain';
        image.alt = '';
        image.draggable = false;
        const status = loadingStatus();
        const retry = document.createElement('button');
        retry.className = 'footprints-map-retry';
        retry.type = 'button';
        retry.hidden = true;
        stage.append(image);
        addTravelOverlay(stage, map, definition);
        const insetTitles = (map.insets || []).map(inset => {
            const title = document.createElement('span');
            title.className = 'footprints-preview-inset-title';
            title.style.left = `${(inset.frame.x + 28) / map.width * 100}%`;
            title.style.top = `${(inset.frame.y + 80) / map.height * 100}%`;
            stage.append(title);
            return { inset, title };
        });
        viewport.append(stage);
        box.append(viewport, status, retry);
        const openButton = document.createElement('button');
        openButton.type = 'button';
        openButton.className = 'footprints-map-open';
        openButton.setAttribute('aria-haspopup', 'dialog');
        const instance = {
            definition, map, box, viewport, stage,
            view: map.views[definition.defaultView] ? definition.defaultView : Object.keys(map.views)[0],
            viewOrder: Object.keys(map.views), viewButtons: new Set(),
            visible: false, viewer: null, detailed: null, pending: null,
            updateViewButtons() { updateViewButtons(this); },
            setView(view) {
                if (!this.viewOrder.includes(view)) return;
                this.view = view;
                box.dataset.mapView = view;
                this.updateViewButtons();
                this.updateHitView?.();
                this.loadAssets();
            },
            loadAssets() {
                if (!this.visible) return;
                attachPreviewHits(this);
                const url = imageUrl(map.views[this.view].image);
                if (image.getAttribute('src') === url) {
                    this.pending = null;
                    retry.hidden = true;
                    setStatus(box, status, false, false);
                    return;
                }
                if (this.pending === url) return;
                this.pending = url;
                retry.hidden = true;
                setStatus(box, status, true, false);
                loadImage(url).then(() => {
                    if (this.pending !== url || !box.isConnected) return;
                    image.src = url;
                    setStatus(box, status, false, false);
                }).catch(() => {
                    if (this.pending !== url || !box.isConnected) return;
                    setStatus(box, status, false, true);
                    retry.hidden = false;
                }).finally(() => { if (this.pending === url) this.pending = null; });
            },
            updateTransform() {
                const fit = Math.min(viewport.clientWidth / map.width, viewport.clientHeight / map.height);
                stage.style.width = `${map.width * fit}px`;
                stage.style.height = `${map.height * fit}px`;
                stage.style.transform = 'translate(-50%, -50%)';
                stage.style.setProperty('--footprints-inset-title-size', `${Math.max(7, 70 * fit)}px`);
                this.hitSvg?.querySelector('pattern')?.setAttribute('patternTransform', `scale(${1 / Math.max(fit, 0.01)}) rotate(35)`);
                this.detailed?.updateTransform();
            },
            openViewer() {
                if (this.viewer) return;
                const returnFocus = document.activeElement;
                const viewer = document.createElement('dialog');
                viewer.className = 'footprints-map-viewer';
                viewer.setAttribute('aria-labelledby', `footprints-viewer-title-${definition.id}`);
                const header = document.createElement('div');
                header.className = 'footprints-viewer-header';
                const title = document.createElement('h2');
                title.id = `footprints-viewer-title-${definition.id}`;
                title.dataset.atlasTitle = definition.id;
                title.textContent = localized(definition.title);
                const close = document.createElement('button');
                close.type = 'button';
                close.className = 'footprints-viewer-close';
                close.textContent = '×';
                close.setAttribute('aria-label', currentCopy().close);
                close.addEventListener('click', () => viewer.close());
                header.append(title, close);
                const fullBox = document.createElement('div');
                fullBox.id = `${definition.id}LargeMap`;
                fullBox.className = 'footprints-map-box footprints-map-shell';
                fullBox.style.backgroundColor = map.display_background;
                const poster = image.cloneNode();
                poster.className = 'footprints-map-poster';
                const loading = loadingStatus('fullLoading');
                fullBox.append(poster, loading);
                const hint = document.createElement('p');
                hint.className = 'footprints-map-hint';
                hint.dataset.atlasCopy = 'hint';
                hint.textContent = currentCopy().hint;
                viewer.append(header, fullBox, hint);
                viewer.addEventListener('keydown', event => event.stopPropagation());
                viewer.addEventListener('close', () => {
                    if (this.detailed) {
                        this.setView(this.detailed.view);
                        this.detailed.viewer = null;
                        this.detailed = null;
                    }
                    viewer.remove();
                    this.viewer = null;
                    if (document.activeElement === document.body) returnFocus?.focus?.({ preventScroll: true });
                }, { once: true });
                document.body.append(viewer);
                this.viewer = viewer;
                viewer.showModal();
                const start = async () => {
                    fullBox.querySelector('.footprints-map-retry')?.remove();
                    setStatus(fullBox, loading, true, false, true);
                    try {
                        const data = await loadDetailedMap(map);
                        if (!viewer.open) return;
                        this.detailed = createMapInstance(definition, data, fullBox, viewer, this.view, poster);
                        header.insertBefore(viewToggleFor(this.detailed), close);
                        this.detailed.updateTransform();
                        if (document.activeElement === close || document.activeElement === viewer) {
                            this.detailed.viewport.focus({ preventScroll: true });
                        }
                    } catch {
                        if (!viewer.open) return;
                        setStatus(fullBox, loading, false, true, true);
                        const retryDetail = retry.cloneNode();
                        retryDetail.hidden = false;
                        retryDetail.textContent = currentCopy().retry;
                        retryDetail.dataset.atlasCopy = 'retry';
                        retryDetail.addEventListener('click', start);
                        fullBox.append(retryDetail);
                    }
                };
                start();
            },
            updateLanguage() {
                this.updateViewButtons();
                openButton.textContent = `↗ ${currentCopy().expand}`;
                openButton.setAttribute('aria-label', currentCopy().expand);
                retry.textContent = currentCopy().retry;
                insetTitles.forEach(({ inset, title }) => { title.textContent = localized(inset.title); });
                this.updateHitLanguage?.();
                this.viewer?.querySelector('.footprints-viewer-close').setAttribute('aria-label', currentCopy().close);
                this.detailed?.updateLanguage();
            }
        };
        retry.addEventListener('click', () => instance.loadAssets());
        openButton.addEventListener('click', () => instance.openViewer());
        const actions = document.createElement('div');
        actions.className = 'footprints-map-title-actions';
        actions.append(viewToggleFor(instance), openButton);
        box.closest('.footprints-map-card').querySelector('.map-card-title').append(actions);
        instance.setView(instance.view);
        instance.updateLanguage();
        instance.updateTransform();
        if ('IntersectionObserver' in window) {
            instance.observer = new IntersectionObserver(entries => {
                instance.visible = entries[0].isIntersecting;
                instance.loadAssets();
            }, { root: box.closest('.portal-panel-body'), rootMargin: '120px 0px' });
            instance.observer.observe(box);
        } else {
            instance.visible = true;
            instance.loadAssets();
        }
        return instance;
    }

    function matchVisited(map, item, byId) {
        if (item?.visited === false) return false;
        if (item?.visited === true || item?.active === true) return true;
        const candidateIds = [item?.id, item?.name, item?.label].flatMap(value => {
            if (value && typeof value === 'object') return Object.values(value);
            return value;
        }).filter(Boolean).map(normaliseId);
        if (candidateIds.some(id => byId.has(id))) return true;
        if (Array.isArray(map.visited)) {
            return map.visited.some(value => {
                const values = [value?.id, value?.name, value?.label, value].flatMap(entry => {
                    if (entry && typeof entry === 'object') return Object.values(entry);
                    return entry;
                }).filter(Boolean).map(normaliseId);
                return values.some(id => candidateIds.includes(id));
            });
        }
        const siteVisited = typeof visited !== 'undefined' ? visited : window.visited;
        if (Array.isArray(siteVisited)) {
            return candidateIds.some(id => siteVisited.map(normaliseId).includes(id));
        }
        return false;
    }

    function regionFor(item, regions) {
        const candidates = [item?.region, item?.regionId, item?.area, item?.province, item?.parent]
            .flatMap(value => value && typeof value === 'object' ? [value.id, value.name] : value)
            .filter(Boolean).map(normaliseId);
        if (!candidates.length) return null;
        return regions.find(region => candidates.includes(normaliseId(region.id)) || candidates.includes(normaliseId(region.name))) || null;
    }

    function createMapInstance(definition, map, box, viewer, initialView, poster) {
        const instanceId = `${definition.id}-${++mapInstanceSerial}`;
        const width = Number(map.width || map.projection?.width || 1000);
        const height = Number(map.height || map.projection?.height || 650);
        const source = imageUrl(map.image || map.raster || map.src);
        const colorSource = imageUrl(map.color_image || map.colorImage || map.image);
        // 粗图的地区归并与到访标记由 atlas 生成器维护；不能在显示层按国家名猜测到访记录。
        // 两种视图各自裁切原生彩色 Blender 图，只切换图层，保留同一套缩放/平移与输入监听。
        const overview = map.overview;
        const overviewRegions = Array.isArray(overview?.regions) ? overview.regions : [];
        const hasOverview = Boolean(overview && Array.isArray(overview.regions));
        const overviewColorSource = imageUrl(overview?.color_image);
        const cultural = definition.id === 'china' ? map.cultural : null;
        const culturalRegions = Array.isArray(cultural?.regions) ? cultural.regions : [];
        const hasCultural = Boolean(cultural && culturalRegions.length);
        const viewOrder = hasCultural ? ['overview', 'cultural', 'detail'] : (hasOverview ? ['overview', 'detail'] : ['detail']);
        const culturalColorSource = imageUrl(cultural?.color_image);
        const sources = {
            terrain: [imageUrl(map.preview?.image) || source, source],
            detail: [imageUrl(map.preview?.color_image) || colorSource, colorSource],
            overview: [imageUrl(overview?.preview_color_image) || overviewColorSource, overviewColorSource],
            cultural: [imageUrl(cultural?.preview_color_image) || culturalColorSource, culturalColorSource]
        };
        const regions = Array.isArray(map.regions) ? map.regions : [];
        const citySource = Array.isArray(map.cities)
            ? map.cities
            : Array.isArray(map.visited)
                ? map.visited
                : regions;
        const cities = interactionRegions(citySource.map(item => typeof item === 'string' ? { id: item, name: item } : (item || {})), map.territories?.detail);
        const visitedSource = Array.isArray(map.visited) ? map.visited : [];
        const visitedIds = new Set(visitedSource.flatMap(item => [item?.id, item?.name, item?.label, item]).flatMap(value => {
            if (value && typeof value === 'object') return Object.values(value);
            return value;
        }).filter(Boolean).map(normaliseId));
        const culturalIsVisited = region => region?.visited === true;
        const culturalLabel = nameOf;
        const regionById = new Map(regions.flatMap(region => [
            [normaliseId(region.id), region], [normaliseId(region.name), region]
        ]));
        box.replaceChildren();
        box.classList.add('footprints-map-shell');
        box.style.aspectRatio = `${width} / ${height}`;
        box.style.backgroundColor = map.display_background || map.background || '#8098a5';
        box.setAttribute('role', 'region');
        box.setAttribute('aria-label', mapDefinition(definition.id).label[currentLanguage] || mapDefinition(definition.id).label.en);
        const viewport = document.createElement('div');
        viewport.className = 'footprints-map-viewport';
        viewport.tabIndex = 0;
        viewport.setAttribute('aria-keyshortcuts', 'ArrowLeft ArrowRight ArrowUp ArrowDown + - 0');
        const stage = document.createElement('div');
        stage.className = 'footprints-map-stage';
        stage.style.aspectRatio = `${width} / ${height}`;
        const terrain = document.createElement('img');
        terrain.className = 'footprints-map-terrain';
        terrain.alt = '';
        terrain.draggable = false;
        terrain.decoding = 'async';
        const status = loadingStatus('fullLoading');
        const svg = svgElement('svg', {
            class: 'footprints-map-svg', viewBox: `0 0 ${width} ${height}`,
            preserveAspectRatio: 'none', focusable: 'false', role: 'group',
            'aria-label': definition.label[currentLanguage] || definition.label.en
        });
        const defs = svgElement('defs');
        const detailLayer = svgElement('g', { 'data-atlas-view': 'detail' });
        const overviewLayer = svgElement('g', { 'data-atlas-view': 'overview' });
        const culturalLayer = svgElement('g', { 'data-atlas-view': 'cultural' });
        const mainlandClip = mainMapClip(defs, map, instanceId);
        if (mainlandClip) [detailLayer, overviewLayer, culturalLayer].forEach(layer => layer.setAttribute('clip-path', mainlandClip));
        const insetLayer = svgElement('g', { class: 'footprints-map-insets' });
        const fillGroup = svgElement('g', { class: 'footprints-map-visited-terrain' });
        const cityGroup = svgElement('g', { class: 'footprints-map-cities' });
        const overviewFillGroup = svgElement('g', { class: 'footprints-map-visited-terrain' });
        const overviewRegionGroup = svgElement('g', { class: 'footprints-map-regions' });
        const culturalFillGroup = svgElement('g', { class: 'footprints-map-visited-terrain' });
        const culturalRegionGroup = svgElement('g', { class: 'footprints-map-regions' });
        detailLayer.append(fillGroup, cityGroup);
        overviewLayer.append(overviewFillGroup, overviewRegionGroup);
        culturalLayer.append(culturalFillGroup, culturalRegionGroup);
        svg.append(defs, detailLayer, overviewLayer, culturalLayer, insetLayer);
        stage.append(terrain, svg);
        addTravelOverlay(stage, map, definition);
        viewport.append(stage);
        const retry = document.createElement('button');
        retry.className = 'footprints-map-retry';
        retry.type = 'button';
        retry.hidden = true;
        box.append(viewport, poster, status, retry);
        const assets = {
            terrain: 'loading', detail: 'loading',
            overview: hasOverview ? 'loading' : 'unavailable',
            cultural: hasCultural ? 'loading' : 'unavailable'
        };
        const assetLevels = { terrain: 0, detail: 0, overview: 0, cultural: 0 };
        const pendingAssets = new Set();
        const assetElements = { terrain };
        const insetRecords = [];
        // 每种彩色图独立记录加载状态：粗图损坏时仍允许切回可用的明细图，不能锁死整张卡片。
        const updateAssetState = () => {
            const failed = assets.terrain === 'error' || assets[instance.view] === 'error'
                || insetRecords.some(record => record.failed);
            const loading = !failed && (assets.terrain === 'loading' || assets[instance.view] === 'loading'
                || insetRecords.some(record => record.pending.size > 0));
            setStatus(box, status, loading, failed, true);
            retry.hidden = !failed;
            const fullResolution = assetLevels.terrain === 2
                && (!assetElements[instance.view] || assetLevels[instance.view] === 2);
            box.dataset.mapResolution = fullResolution ? 'full' : 'preview';
            if (assetLevels.terrain >= 1 && (!assetElements[instance.view] || assetLevels[instance.view] >= 1)) poster.remove();
        };
        const requestAsset = (kind, level) => {
            const element = assetElements[kind];
            if (!element) { assets[kind] = 'ready'; return; }
            if (assetLevels[kind] >= level) return;
            const url = sources[kind][level - 1];
            const requestKey = `${kind}:${level}`;
            if (pendingAssets.has(requestKey)) return;
            pendingAssets.add(requestKey);
            if (!assetLevels[kind]) assets[kind] = 'loading';
            loadImage(url).then(() => {
                if (!box.isConnected || assetLevels[kind] >= level || (level === 2 && !instance.viewer)) return;
                if (kind === 'terrain') element.src = url;
                else element.setAttribute('href', url);
                assetLevels[kind] = level;
                assets[kind] = 'ready';
            }).catch(() => {
                if (!assetLevels[kind]) assets[kind] = 'error';
            }).finally(() => {
                pendingAssets.delete(requestKey);
                updateAssetState();
            });
        };
        const instance = {
            definition, map, box, viewport, stage, svg, source, colorSource, width, height,
            cities, regions, regionById, visitedIds,
            view: viewOrder.includes(initialView) ? initialView : viewOrder.includes(definition.defaultView) ? definition.defaultView : viewOrder[0],
            viewOrder, viewButtons: new Set(),
            maxScale: definition.maxScale,
            scale: 1, panX: 0, panY: 0, activeCity: null, viewer,
            loadAssets() {
                if (!this.viewer) return;
                if (this.view === 'detail') this.loadDetailBoundaries?.();
                const level = this.scale > 1.15 ? 2 : 1;
                for (const kind of ['terrain', this.view]) {
                    requestAsset(kind, level);
                }
                this.loadInsets(level);
                updateAssetState();
            },
            updateTransform() {
                const viewportWidth = viewport.clientWidth;
                const viewportHeight = viewport.clientHeight;
                if (!viewportWidth || !viewportHeight) return;
                const fitScale = Math.min(viewportWidth / width, viewportHeight / height);
                const fitWidth = width * fitScale;
                const fitHeight = height * fitScale;
                this.fitWidth = fitWidth;
                this.scale = Math.max(1, Math.min(this.maxScale, this.scale));
                svg.style.setProperty('--footprints-label-size', `${12 / (fitScale * this.scale)}px`);
                svg.style.setProperty('--footprints-label-outline', `${3 / (fitScale * this.scale)}px`);
                svg.querySelector('pattern')?.setAttribute('patternTransform', `scale(${1 / (fitScale * this.scale)}) rotate(35)`);
                const maxPanX = Math.max(0, (fitWidth * this.scale - viewportWidth) / 2);
                const maxPanY = Math.max(0, (fitHeight * this.scale - viewportHeight) / 2);
                this.panX = Math.min(maxPanX, Math.max(-maxPanX, this.panX));
                this.panY = Math.min(maxPanY, Math.max(-maxPanY, this.panY));
                stage.style.width = `${fitWidth * this.scale}px`;
                stage.style.height = `${fitHeight * this.scale}px`;
                stage.style.transform = `translate3d(calc(-50% + ${this.panX}px), calc(-50% + ${this.panY}px), 0)`;
                viewport.style.touchAction = this.scale > 1 || this.viewer ? 'none' : 'pan-y';
                viewport.classList.toggle('is-zoomed', this.scale > 1);
                box.querySelector('[data-map-action="zoom-out"]')?.toggleAttribute('disabled', this.scale <= 1);
                box.querySelector('[data-map-action="zoom-in"]')?.toggleAttribute('disabled', this.scale >= this.maxScale);
                const readout = box.querySelector('.footprints-map-zoom');
                if (readout) readout.textContent = `${Math.round(this.scale * 100)}%`;
            },
            zoomTo(value, clientX, clientY) {
                const bounds = viewport.getBoundingClientRect();
                const anchorX = clientX == null ? 0 : clientX - bounds.left - bounds.width / 2;
                const anchorY = clientY == null ? 0 : clientY - bounds.top - bounds.height / 2;
                const scale = Math.max(1, Math.min(this.maxScale, value));
                const ratio = scale / this.scale;
                this.panX = anchorX + (this.panX - anchorX) * ratio;
                this.panY = anchorY + (this.panY - anchorY) * ratio;
                this.scale = scale;
                if (this.scale === 1) { this.panX = 0; this.panY = 0; }
                this.updateTransform();
                this.loadAssets();
            },
            zoomBy(factor, clientX, clientY) {
                this.zoomTo(this.scale * factor, clientX, clientY);
            },
            resetView() {
                this.scale = 1; this.panX = 0; this.panY = 0; this.updateTransform();
            },
            updateViewButtons() { updateViewButtons(this); },
            setView(view) {
                if (!this.viewOrder.includes(view)) return;
                this.view = view;
                this.setActive(null, true);
                box.dataset.mapView = view;
                [[detailLayer, 'detail'], [overviewLayer, 'overview'], [culturalLayer, 'cultural']].forEach(([layer, mode]) => {
                    const active = mode === view;
                    layer.style.display = active ? '' : 'none';
                    layer.setAttribute('aria-hidden', String(!active));
                });
                this.updateViewButtons();
                this.updateInsetsLanguage();
                this.loadAssets();
                updateAssetState();
            },
            setActive(city, force = false) {
                if (this.activeCity === city && !force) return;
                this.activeCity = city || null;
                svg.querySelectorAll('.footprints-city.is-active').forEach(element => element.classList.remove('is-active'));
                if (city) city.element?.classList.add('is-active');
                this.showRegionTip?.(city?.data || null);
            },
            updateLanguage() {
                const labels = currentCopy();
                retry.textContent = labels.retry;
                updateAssetState();
                this.updateViewButtons();
                this.updateInsetsLanguage();
                box.querySelector('.footprints-map-controls')?.setAttribute('aria-label', labels.controls);
                box.querySelectorAll('[data-map-action="zoom-in"]').forEach(button => button.setAttribute('aria-label', labels.zoomIn));
                box.querySelectorAll('[data-map-action="zoom-out"]').forEach(button => button.setAttribute('aria-label', labels.zoomOut));
                box.querySelectorAll('[data-map-action="reset"]').forEach(button => button.setAttribute('aria-label', labels.reset));
                box.querySelectorAll('[data-map-action="maximum"]').forEach(button => button.setAttribute('aria-label', labels.maximum));
                box.querySelectorAll('[data-map-action="expand"]').forEach(button => {
                    button.setAttribute('aria-label', labels.expand);
                    button.textContent = labels.expand;
                });
                box.querySelectorAll('[data-map-action]').forEach(button => { button.title = button.getAttribute('aria-label'); });
                this.viewer?.querySelector('.footprints-viewer-close').setAttribute('aria-label', labels.close);
                const card = document.querySelector(`[data-atlas-card="${definition.id}"]`);
                const openButton = card.querySelector('.footprints-map-open');
                if (openButton) { openButton.textContent = `↗ ${labels.expand}`; openButton.setAttribute('aria-label', labels.expand); }
                svg.querySelectorAll('[data-city-id], [data-region-id], [data-cultural-id]').forEach(element => {
                    const city = element._footprintsCity;
                    const label = city ? (element.hasAttribute('data-cultural-id') ? culturalLabel(city.data) : nameOf(city.data)) : '';
                    element.setAttribute('aria-label', `${label}${city && isRestricted(city.data) ? ' · ' + restrictionLabel() : ''}`);
                    element.querySelector?.('title')?.replaceChildren(document.createTextNode(label));
                    const text = element.querySelector?.('.footprints-city-label-text');
                    if (text) text.textContent = label;
                });
                const focused = document.activeElement?._footprintsCity;
                this.showRegionTip?.((focused && matchMedia('(hover: none)').matches ? focused : this.activeCity || focused)?.data || null);
            }
        };

        instance.showRegionTip = tooltipFor(box);

        function createInsetRecord(inset, index) {
            const frame = inset?.frame || inset?.placement;
            const insetWidth = Number(frame?.width || inset?.width || 0);
            const insetHeight = Number(frame?.height || inset?.height || 0);
            const insetX = Number(frame?.x || 0);
            const insetY = Number(frame?.y || 0);
            if (!(insetWidth > 0 && insetHeight > 0)) return null;
            const nativeWidth = Number(inset.width || insetWidth);
            const nativeHeight = Number(inset.height || insetHeight);
            const imageWidth = Math.min(insetWidth - 32, (insetHeight - 116) * nativeWidth / nativeHeight);
            const imageHeight = imageWidth * nativeHeight / nativeWidth;
            const title = svgElement('text', {
                x: 28, y: 80, class: 'footprints-map-inset-title', 'data-inset-title': inset.id || index
            });
            const frameRect = svgElement('rect', {
                x: 0, y: 0, width: insetWidth, height: insetHeight,
                class: 'footprints-map-inset-frame'
            });
            const imageViewport = svgElement('svg', {
                x: (insetWidth - imageWidth) / 2,
                y: 100 + (insetHeight - 116 - imageHeight) / 2,
                width: imageWidth, height: imageHeight,
                viewBox: `0 0 ${nativeWidth} ${nativeHeight}`,
                preserveAspectRatio: 'xMidYMid meet', overflow: 'hidden',
                class: 'footprints-map-inset-viewport'
            });
            const insetDefs = svgElement('defs');
            const terrainImage = svgElement('image', {
                x: 0, y: 0, width: nativeWidth, height: nativeHeight,
                preserveAspectRatio: 'none', class: 'footprints-map-inset-terrain'
            });
            const colourImage = svgElement('image', {
                x: 0, y: 0, width: nativeWidth, height: nativeHeight,
                preserveAspectRatio: 'none', class: 'footprints-map-inset-colour'
            });
            const group = svgElement('g', {
                class: 'footprints-map-inset', transform: `translate(${insetX} ${insetY})`, 'data-inset-id': inset.id || index
            });
            imageViewport.append(insetDefs, terrainImage, colourImage);
            group.append(frameRect, imageViewport, title);
            insetLayer.append(group);
            const overviewInset = inset.overview || null;
            const terrainSources = [
                imageUrl(inset.preview?.image || overviewInset?.preview_image || inset.image),
                imageUrl(inset.image || overviewInset?.image)
            ].filter(Boolean);
            const regions = Array.isArray(overviewInset?.regions) ? overviewInset.regions : Array.isArray(inset.regions) ? inset.regions : [];
            const insetHits = svgElement('g', { class: 'footprints-map-inset-hits' });
            regions.forEach((region, regionIndex) => {
                const path = geometryPath(region.boundary_path || region.path || region.geometry || region.d);
                if (path) appendRegionHit(insetHits, region, path, centerOf(region, path), 'data-region-id', regionIndex);
            });
            imageViewport.append(insetHits);
            const visitedRegions = regions.filter(region => region?.visited === true && geometryPath(region.path || region.geometry || region.d));
            const colourSources = visitedRegions.length ? [
                imageUrl(inset.preview?.color_image || overviewInset?.preview_color_image || inset.color_image),
                imageUrl(inset.color_image || overviewInset?.color_image)
            ].filter(Boolean) : [];
            const visitedClipId = `footprints-${instanceId}-inset-${normaliseId(inset.id || index)}-${index}-visited`;
            const visitedClip = svgElement('clipPath', { id: visitedClipId, clipPathUnits: 'userSpaceOnUse' });
            visitedRegions.forEach(region => visitedClip.append(svgElement('path', { d: geometryPath(region.path || region.geometry || region.d), 'clip-rule': 'evenodd' })));
            insetDefs.append(visitedClip);
            if (visitedClip.childElementCount) {
                colourImage.setAttribute('clip-path', `url(#${visitedClipId})`);
            } else if (!colourSources.length) {
                colourImage.style.display = 'none';
            }
            const record = {
                inset, group, title, terrainImage, colourImage, terrainSources, colourSources,
                terrainLevel: 0, colourLevel: 0, pending: new Set(), failed: false,
                load(level) {
                    const requests = [[terrainImage, terrainSources, 'terrainLevel'], [colourImage, colourSources, 'colourLevel']];
                    requests.forEach(([element, sources, key]) => {
                        if (!sources.length || record[key] >= level) return;
                        const url = sources[Math.min(level - 1, sources.length - 1)];
                        const requestKey = `${key}:${level}`;
                        if (record.pending.has(requestKey)) return;
                        record.pending.add(requestKey);
                        record.failed = false;
                        loadImage(url).then(() => {
                            if (!box.isConnected || record[key] >= level) return;
                            element.setAttribute('href', url);
                            record[key] = level;
                            group.classList.remove('is-unavailable');
                        }).catch(() => {
                            record.failed = true;
                            if (!record[key] && ((key === 'terrainLevel' && !colourSources.length) || (key === 'colourLevel' && !terrainSources.length))) {
                                group.classList.add('is-unavailable');
                            }
                        }).finally(() => { record.pending.delete(requestKey); updateAssetState(); });
                    });
                },
                updateLanguage() { title.textContent = localized(inset.title || inset.name || inset.id); }
            };
            record.updateLanguage();
            return record;
        }

        (Array.isArray(map.insets) ? map.insets : []).forEach((inset, index) => {
            const record = createInsetRecord(inset, index);
            if (record) insetRecords.push(record);
        });
        box.classList.toggle('has-map-insets', insetRecords.length > 0);
        instance.loadInsets = level => insetRecords.forEach(record => record.load(level));
        instance.updateInsetsLanguage = () => insetRecords.forEach(record => record.updateLanguage());

        function appendRegionHit(target, item, path, center, attribute, index, sourceView) {
            const group = svgElement('g', {
                class: item.boundary_path ? 'footprints-city has-region-boundary' : 'footprints-city', tabindex: 0, role: 'button',
                [attribute]: item.id || nameOf(item) || `region-${index}`
            });
            group._footprintsCity = { data: item, element: group };
            group.setAttribute('aria-disabled', String(!canExplore(item)));
            if (canExplore(item)) group.setAttribute('aria-haspopup', 'dialog');
            if (item.root) group.dataset.territory = item.root;
            if (isRestricted(item)) {
                group.classList.add('is-restricted');
            }
            const displayName = attribute === 'data-cultural-id' ? culturalLabel(item) : nameOf(item);
            group.append(svgElement('path', { d: path, class: 'footprints-city-hit', fill: 'transparent', stroke: 'transparent', 'vector-effect': 'non-scaling-stroke' }));
            if (item.boundary_path) {
                group.append(svgElement('path', { d: item.boundary_path, class: 'footprints-cultural-boundary',
                    'vector-effect': 'non-scaling-stroke' }));
            }
            const label = svgElement('text', { x: center[0], y: center[1] - 9, class: 'footprints-city-label-text', 'text-anchor': 'middle' });
            label.textContent = displayName;
            group.append(label);
            const title = svgElement('title');
            title.textContent = displayName;
            group.prepend(title);
            group.addEventListener('pointerenter', event => {
                if (event.pointerType !== 'touch' && !(matchMedia('(hover: none)').matches && document.activeElement?._footprintsCity)) {
                    instance.setActive(group._footprintsCity);
                }
            });
            group.addEventListener('pointerleave', () => {
                if (instance.activeCity === group._footprintsCity) instance.setActive(document.activeElement?._footprintsCity || null);
            });
            group.addEventListener('focus', () => instance.setActive(group._footprintsCity));
            group.addEventListener('blur', () => {
                if (instance.activeCity === group._footprintsCity) instance.setActive(null);
            });
            group.addEventListener('click', event => { event.stopPropagation(); instance.setActive(group._footprintsCity, true); openRegion(definition, item, sourceView || instance.view, group); });
            group.addEventListener('keydown', event => {
                if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); instance.setActive(group._footprintsCity, true); openRegion(definition, item, sourceView || instance.view, group); }
            });
            target.append(group);
        }

        // 城市与沿途走廊共用一个裁切：显露 Blender 的彩色地形，不覆盖色块或绘制路线描边。
        // 到访名单与行程请修改生成脚本的输入，具体步骤见 tools/relief-atlas/ADDING-FOOTPRINTS.md。
        const visitedClipId = `footprints-${instanceId}-visited`;
        const visitedClip = terrainMask(defs, visitedClipId, width, height);

        // Sparse city layers still leave every country/province discoverable.
        // Put those broad hit areas underneath the finer administrative shapes.
        const cityIds = new Set(cities.map(city => city.id));
        interactionRegions(overviewRegions, map.territories?.overview).forEach((region, index) => {
            if (cityIds.has(region.id)) return;
            const path = geometryPath(region.boundary_path || region.path);
            if (path) appendRegionHit(cityGroup, region, path, centerOf(region, path), 'data-region-id', index, 'overview');
        });
        const addCity = (city, index) => {
            const region = regionFor(city, regions) || regionById.get(normaliseId(city?.id)) || regionById.get(normaliseId(city?.name));
            const path = geometryPath(city.boundary_path || city.geometry || city.path || city.d) || geometryPath(region?.geometry || region?.path || region?.d);
            const visitedCity = matchVisited(map, city, visitedIds) || Boolean(city.visited);
            if (!path) return;
            const center = centerOf(city, path || geometryPath(region?.geometry));
            if (visitedCity) visitedClip.append(svgElement('path', { d: path, 'fill-rule': 'evenodd', 'data-clip-city': city.id }));
            appendRegionHit(cityGroup, city, path, center, 'data-city-id', index);
        };
        cities.forEach(addCity);
        if (map.regions_file) {
            let state = 'idle';
            instance.loadDetailBoundaries = () => {
                if (state !== 'idle') return;
                state='loading';
                loadHits(map.regions_file).then(items => {
                    if (!instance.viewer || !box.isConnected) return;
                    items.forEach(addCity);
                    state='ready'; instance.updateLanguage(); delete box.dataset.hitError;
                }).catch(() => { state='idle'; box.dataset.hitError='true'; });
            };
        }

        (map.routes || []).forEach(route => {
            // corridor_path 由真实路网按公里宽度缓冲并裁到陆地；缺失时应重建数据，不能补一条彩色描边。
            if (!route.corridor_path) return;
            visitedClip.append(svgElement('path', {
                d: route.corridor_path, 'fill-rule': 'evenodd',
                'data-route-id': route.id, 'data-corridor-width-km': route.corridor_width_km
            }));
        });
        if (visitedClip.childElementCount) {
            assetElements.detail = svgElement('image', { x: 0, y: 0, width, height, preserveAspectRatio: 'none', class: 'footprints-map-visited-image', mask: `url(#${visitedClipId})` });
            fillGroup.append(assetElements.detail);
        }

        // overview.regions.visited 是粗图唯一的点亮依据。路过省份不算到访，路线只在明细图显示。
        // 彩色材质必须由生成器按省／文化区／国家烤制，特别是欧美同一国家保持一种颜色。
        const overviewClipId = `footprints-${instanceId}-overview-visited`;
        const overviewClip = terrainMask(defs, overviewClipId, width, height);
        overviewRegions.forEach((region, index) => {
            const path = geometryPath(region.geometry || region.boundary_path || region.path || region.d);
            if (!path) return;
            if (region.visited === true) {
                overviewClip.append(svgElement('path', { d: path, 'fill-rule': 'evenodd', 'data-clip-region': region.id }));
            }
        });
        interactionRegions(overviewRegions, map.territories?.overview).forEach((region, index) => {
            const path = geometryPath(region.boundary_path || region.path);
            if (path) appendRegionHit(overviewRegionGroup, region, path, centerOf(region, path), 'data-region-id', index);
        });
        if (overviewClip.childElementCount && overviewColorSource) {
            assetElements.overview = svgElement('image', { x: 0, y: 0, width, height, preserveAspectRatio: 'none', class: 'footprints-map-visited-image', mask: `url(#${overviewClipId})` });
            overviewFillGroup.append(assetElements.overview);
        }

        const culturalClipId = 'footprints-' + instanceId + '-cultural-visited';
        const culturalClip = terrainMask(defs, culturalClipId, width, height);
        culturalRegions.forEach((region, index) => {
            const path = geometryPath(region.geometry || region.boundary_path || region.path || region.d);
            if (!path) return;
            if (culturalIsVisited(region)) {
                culturalClip.append(svgElement('path', { d: path, 'fill-rule': 'evenodd', 'data-clip-cultural': region.id }));
            }
        });
        interactionRegions(culturalRegions, map.territories?.cultural).forEach((region, index) => {
            const path = geometryPath(region.geometry || region.boundary_path || region.path || region.d);
            if (path) appendRegionHit(culturalRegionGroup, region, path, centerOf(region, path), 'data-cultural-id', index);
        });
        if (culturalClip.childElementCount && culturalColorSource) {
            assetElements.cultural = svgElement('image', { x: 0, y: 0, width, height, preserveAspectRatio: 'none',
                class: 'footprints-map-visited-image', mask: 'url(#' + culturalClipId + ')' });
            culturalFillGroup.append(assetElements.cultural);
        }

        retry.addEventListener('click', () => instance.loadAssets());
        box.append(controlsFor(instance));
        const north = document.createElement('div');
        north.className = 'footprints-map-north';
        north.setAttribute('aria-hidden', 'true');
        north.textContent = 'N ↑';
        box.append(north);
        instance.setView(instance.view);
        instance.updateTransform();
        instance.loadAssets();
        let drag = null;
        let suppressClick = false;
        viewport.addEventListener('pointerdown', event => {
            event.stopPropagation();
            if (event.pointerType === 'touch' || event.button !== 0) return;
            suppressClick = false;
            if (instance.scale <= 1) return;
            drag = { id: event.pointerId, x: event.clientX, y: event.clientY, panX: instance.panX, panY: instance.panY };
            viewport.classList.add('is-dragging');
            event.stopPropagation();
        });
        viewport.addEventListener('pointermove', event => {
            event.stopPropagation();
            if (!drag || drag.id !== event.pointerId) return;
            if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) > 4) {
                suppressClick = true;
                viewport.setPointerCapture?.(event.pointerId);
            }
            instance.panX = drag.panX + event.clientX - drag.x;
            instance.panY = drag.panY + event.clientY - drag.y;
            instance.updateTransform();
            event.stopPropagation();
        });
        const finishDrag = event => {
            event.stopPropagation();
            if (!drag || drag.id !== event.pointerId) return;
            drag = null;
            viewport.classList.remove('is-dragging');
            viewport.releasePointerCapture?.(event.pointerId);
            event.stopPropagation();
        };
        viewport.addEventListener('pointerup', finishDrag);
        viewport.addEventListener('pointercancel', finishDrag);
        viewport.addEventListener('click', event => {
            if (suppressClick) { event.preventDefault(); event.stopImmediatePropagation(); }
        }, true);
        let touchGesture = null;
        const touchState = touches => {
            const first = touches[0];
            const second = touches[1] || first;
            return { x: (first.clientX + second.clientX) / 2, y: (first.clientY + second.clientY) / 2,
                distance: Math.hypot(first.clientX - second.clientX, first.clientY - second.clientY) };
        };
        const beginTouch = event => {
            event.stopPropagation();
            suppressClick = false;
            touchGesture = event.touches.length ? touchState(event.touches) : null;
            if (event.touches.length > 1) event.preventDefault();
        };
        viewport.addEventListener('touchstart', beginTouch, { passive: false });
        viewport.addEventListener('touchmove', event => {
            event.stopPropagation();
            if (!touchGesture || (event.touches.length < 2 && instance.scale <= 1)) return;
            event.preventDefault();
            suppressClick = true;
            const next = touchState(event.touches);
            if (next.distance && touchGesture.distance) instance.zoomBy(next.distance / touchGesture.distance, touchGesture.x, touchGesture.y);
            instance.panX += next.x - touchGesture.x;
            instance.panY += next.y - touchGesture.y;
            instance.updateTransform();
            touchGesture = next;
        }, { passive: false });
        viewport.addEventListener('touchend', event => {
            event.stopPropagation();
            touchGesture = event.touches.length ? touchState(event.touches) : null;
        });
        viewport.addEventListener('touchcancel', () => { touchGesture = null; });
        viewport.addEventListener('dblclick', event => {
            event.preventDefault();
            event.stopPropagation();
            instance.zoomTo(instance.scale >= instance.maxScale ? 1 : instance.scale * 2, event.clientX, event.clientY);
        });
        viewport.addEventListener('wheel', event => {
            if (!event.ctrlKey && !event.metaKey && !instance.viewer) return;
            event.preventDefault();
            event.stopPropagation();
            instance.zoomBy(Math.exp(-Math.max(-180, Math.min(180, event.deltaY)) * 0.003), event.clientX, event.clientY);
        }, { passive: false });
        viewport.addEventListener('keydown', event => {
            event.stopPropagation();
            if (event.key === 'Escape') {
                instance.setActive(null, true);
                if (instance.viewer) { event.preventDefault(); instance.viewer.close(); }
                return;
            }
            if (event.key === '+' || event.key === '=') { event.preventDefault(); instance.zoomBy(1.4); }
            if (event.key === '-' || event.key === '_') { event.preventDefault(); instance.zoomBy(1 / 1.4); }
            if (event.key === '0') { event.preventDefault(); instance.resetView(); }
            if (event.key === 'ArrowLeft') { event.preventDefault(); instance.panX -= 32; instance.updateTransform(); }
            if (event.key === 'ArrowRight') { event.preventDefault(); instance.panX += 32; instance.updateTransform(); }
            if (event.key === 'ArrowUp') { event.preventDefault(); instance.panY -= 32; instance.updateTransform(); }
            if (event.key === 'ArrowDown') { event.preventDefault(); instance.panY += 32; instance.updateTransform(); }
        });
        instance.updateLanguage();
        return instance;
    }

    async function loadAtlas() {
        if (!atlasPromise) {
            atlasPromise = fetch(ATLAS_URL, { credentials: 'same-origin' }).then(response => {
                if (!response.ok) throw new Error(`Atlas HTTP ${response.status}`);
                return response.json();
            }).then(value => {
                if (!value || typeof value !== 'object' || !value.maps) throw new Error('Invalid footprints atlas');
                atlas = value;
                return value;
            }).catch(error => {
                atlasPromise = null;
                atlas = null;
                throw error;
            });
        }
        return atlasPromise;
    }

    async function init(options = {}) {
        root = options.root || document.querySelector('[data-portal-entry="footprints-map"]');
        currentLanguage = options.language || window.state?.currentLang || 'en';
        if (!root) return false;
        const list = replaceLegacyMarkup(root);
        await loadAtlas();
        instances.forEach(instance => instance.observer?.disconnect());
        instances.clear();
        MAP_DEFINITIONS.forEach(definition => {
            const data = mapData(definition);
            const box = list.querySelector(`[data-atlas-card="${definition.id}"] .map-box`);
            if (data && box) instances.set(definition.id, createPreviewInstance(definition, data, box));
        });
        updateLanguage(currentLanguage);
        return instances.size > 0;
    }

    function updateLanguage(language) {
        currentLanguage = language || currentLanguage || 'en';
        policyModule?.setLanguage(currentLanguage);
        window.footprintsRegions?.updateLanguage(currentLanguage);
        instances.forEach(instance => instance.updateLanguage());
        document.querySelectorAll('.footprints-map-attribution .footprints-travel-key').forEach(key => { key.textContent = travelKeyLabel(); });
        document.querySelectorAll('[data-travel-pin]').forEach(pin => {
            pin.title = pin.ariaLabel = `${nameOf({id:pin.dataset.travelPin})} · ${restrictionLabel()}`;
        });
        document.querySelectorAll('[data-atlas-title]').forEach(title => {
            const definition = mapDefinition(title.dataset.atlasTitle);
            title.textContent = definition.title[currentLanguage] || definition.title.en;
        });
        document.querySelectorAll('[data-atlas-copy]').forEach(element => { element.textContent = currentCopy()[element.dataset.atlasCopy]; });
    }

    function resize() {
        instances.forEach(instance => instance.updateTransform());
    }

    function fail(error) {
        console.error('Footprints atlas unavailable:', error);
        const message = currentCopy().unavailable;
        document.querySelectorAll('.footprints-map-box').forEach(box => {
            box.replaceChildren();
            box.classList.remove('is-map-loading');
            box.classList.add('is-map-error');
            box.setAttribute('aria-busy', 'false');
            const notice = document.createElement('div');
            notice.className = 'footprints-map-error';
            notice.textContent = message;
            const retry = document.createElement('button');
            retry.type = 'button';
            retry.className = 'footprints-map-retry';
            retry.textContent = currentCopy().retry;
            retry.addEventListener('click', () => {
                atlasPromise = null;
                atlas = null;
                window.initMaps?.();
            });
            box.append(notice);
            box.append(retry);
        });
    }

    window.footprintsAtlas = { init, updateLanguage, resize, fail, showTravelPolicy, labelFor: id => atlas?.placeNames?.[id] };
})();
