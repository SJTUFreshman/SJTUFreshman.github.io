'use strict';
// Real UI acceptance: navigation changes rendered levels, not just breadcrumb copy.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const { serve } = require('./validate-admin-explorer.cjs');
const ROOT = path.resolve(__dirname, '..');
const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets/maps/hierarchy/manifest.json'), 'utf8'));
const OUT = path.join(ROOT, '.render-work/cultural-hierarchy-validation');
let checks = 0;
function check(value, message) { assert(value, message); checks++; console.log('PASS ' + message); }

async function open(page, options) {
    await page.evaluate(options => window.footprintsRegions.open({ language: 'zh-CN', ...options }), options);
    const dialog = page.locator('.region-explorer[open]');
    await dialog.waitFor();
    return dialog;
}
async function nodeReady(dialog, id) {
    await dialog.page().waitForFunction(id => document.querySelector('.region-explorer[open]')?.dataset.hierarchyId === id, id);
    await dialog.locator('.region-load-status').waitFor({ state: 'detached' });
}
async function branch(dialog, id) {
    const target = dialog.locator(`button[data-hierarchy-target="${id}"]:visible`).last();
    await target.click();
    await nodeReady(dialog, id);
}

async function easternGeography(page, mode) {
    const card = page.locator('[data-atlas-card="east-asia"]');
    const layer = card.locator('[data-hit-view="overview"]');
    const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets/maps/relief/atlas.json'))).maps.east_asia;
    const points = [[139.69,35.69,'archipelago:japan'], [127.68,26.21,'archipelago:ryukyu'],
        [126.98,37.57,'peninsula:korea'], [125.75,39.03,'peninsula:korea-north'], [105.84,21.03,'VNM']];
    for (const [lon,lat,id] of points) {
        const [west,south,east,north]=data.extent_km, radians=Math.PI/180, radius=6378.137;
        const xy=[(radius*(lon-125)*radians*Math.cos(34*radians)-west)*data.width/(east-west),
            (north-radius*lat*radians)*data.height/(north-south)];
        const hit=await layer.locator('path').evaluateAll((paths,xy) =>
            paths.filter(p=>p.isPointInFill(new DOMPoint(...xy))).at(-1)?.dataset.regionId,xy);
        check(hit===id, mode+' geographic pointer at '+lon+', '+lat+' hits '+id+' (got '+hit+')');
    }
    const vietnam=layer.locator('[data-region-id="VNM"]');
    const languages=[['zh-CN','越南'],['zh-TW','越南'],['en','Vietnam']];
    for (const [language,expected] of languages) {
        await page.evaluate(lang=>window.footprintsAtlas.updateLanguage(lang),language);
        await vietnam.focus();
        check(await vietnam.getAttribute('aria-label')===expected &&
            await card.locator('.footprints-region-tip').textContent()===expected,mode+' thumbnail hover and accessible name in '+language);
        const korean=language==='en'?'Korea':language==='zh-TW'?'韓國':'韩国';
        check(await layer.locator('[data-region-id="peninsula:korea"]').getAttribute('aria-label')===korean,
            mode+' Korea uses the selected writing system');
    }
    await card.locator('.footprints-map-open').click();
    const viewer=page.locator('.footprints-map-viewer[open]');
    const large=viewer.locator('.footprints-city[data-region-id="VNM"]').last();
    await large.waitFor({state:'visible'}); await large.focus();
    for (const [language,expected] of languages) {
        await page.evaluate(lang=>window.footprintsAtlas.updateLanguage(lang),language);
        const aria=await large.getAttribute('aria-label'),tip=await viewer.locator('.footprints-region-tip').textContent();
        check(aria===expected && tip===expected,mode+' enlarged map updates the active hover in '+language+' ('+aria+' / '+tip+')');
    }
    await page.evaluate(()=>window.footprintsAtlas.updateLanguage('zh-CN'));
    const northern=viewer.locator('.footprints-city[data-region-id="peninsula:korea-north"]:visible').last();
    await northern.focus(); await northern.press('Enter');
    const dialog=page.locator('.region-explorer[open]');
    await nodeReady(dialog,'people:korean');
    check(await dialog.locator('.region-explorer-title').textContent()==='韩国' &&
          await dialog.locator('.region-travel-restriction').count()===1,mode+' North Korea opens Korea with a separate geographic travel mask');
    await dialog.screenshot({path:path.join(OUT,mode+'-korea.png')});
    await branch(dialog,'culture:korea-pyongan');
    check(await dialog.locator('.region-district[data-unit="admin:cod:KP10"]').count()===1,mode+' Pyongyang opens from Pyeongan');
    await branch(dialog,'admin:cod:KP10');
    check(await dialog.locator('[data-admin-view="whole"], [data-admin-view="urban"]').count()===2,mode+' Pyongyang has both geographic and urban models');
    await dialog.locator('.region-explorer-close').click(); await nodeReady(dialog,'culture:korea-pyongan');
    await dialog.locator('.region-explorer-close').click(); await nodeReady(dialog,'people:korean');
    await dialog.locator('.region-explorer-close').click();
    await viewer.locator('.footprints-viewer-close').click();
    const islands=layer.locator('[data-region-id="archipelago:ryukyu"]');
    await islands.focus(); await islands.press('Enter'); await nodeReady(dialog,'people:ryukyuan');
    for (const suffix of ['amami','okinawa','miyako','yaeyama'])
        check(await dialog.locator('.region-district[data-unit="culture:ryukyu-'+suffix+'"]').count()===1,mode+' Ryukyu includes '+suffix);
    await branch(dialog,'culture:ryukyu-amami');
    check(await dialog.locator('.region-district[data-unit="admin:JPN-3501"]').count()===1,mode+' Amami opens Kagoshima, its current prefecture');
    await dialog.locator('.region-explorer-close').click(); await nodeReady(dialog,'people:ryukyuan');
    await dialog.locator('.region-explorer-close').click();
}

async function smallMapEntries(page, mode) {
    await page.locator('.lang-btn[data-lang="zh-CN"]').click();
    if (await page.locator('#sectionDrawerToggle').count()) {
        await page.locator('#sectionDrawerToggle').click();
        await page.locator('#sectionDrawer [data-portal-id="footprints"]').click();
    } else await page.evaluate(() => openPortalPanel(portalDefinitions.find(portal => portal.id === 'footprints')));
    for (const [cardId, mapId, view, regionId] of [
        ['china', 'china', 'cultural', 'CHN:qingzang'],
        ['east-asia', 'east_asia', 'overview', 'peninsula:korea'],
        ['euro-usa', 'europe_usa', 'overview', 'MEX']
    ]) {
        const card = page.locator(`[data-atlas-card="${cardId}"]`);
        await card.scrollIntoViewIfNeeded();
        await card.locator('.footprints-preview-hits').waitFor();
        const region = card.locator(`[data-hit-view="${view}"] .footprints-preview-hit[data-region-id="${regionId}"]`).first();
        await region.focus();
        check(await region.getAttribute('aria-disabled') === 'false' && (await card.locator('.footprints-region-tip').textContent()).trim(),
            mode + ' ' + cardId + ' small-map region is named and interactive before enlargement');
        await region.press('Enter');
        let dialog = page.locator('.region-explorer[open]');
        await dialog.waitFor();
        await dialog.locator('.region-load-status').waitFor({ state: 'detached' });
        const starts = graph.entryPoints[`${mapId}:${view}:${regionId}`].start;
        const current = await dialog.getAttribute('data-hierarchy-id');
        check(starts.includes(current) || await dialog.locator(`[data-hierarchy-target="${starts[0]}"]`).count() > 0,
            mode + ' ' + cardId + ' actual small-map activation opens its hierarchy');
        await dialog.locator('.region-explorer-close').click();
        await dialog.waitFor({ state: 'detached' });
        check(await card.locator('.footprints-hierarchy-open').count() === 0, mode + ' direct map navigation without a guide button');
    }
}

async function guandongRoute(page, mode) {
    const culture = 'culture:CHN:dongbei-mongdong';
    const city = 'admin:210100';
    const dialog = page.locator('.region-explorer[open]');
    for (const cardId of ['china', 'east-asia', 'world']) {
        const card = page.locator(`[data-atlas-card="${cardId}"]`);
        const region = cardId === 'world' ? 'world-culture:CHN:dongbei-mongdong' : 'CHN:dongbei-mongdong';
        await card.scrollIntoViewIfNeeded();
        const viewer = page.locator('.footprints-map-viewer[open]');
        if (cardId === 'east-asia') await card.locator('.footprints-map-open').click();
        const surface = cardId === 'east-asia' ? viewer : card;
        const hit = surface.locator(`[data-region-id="${region}"]:visible`).last();
        const labels = [['zh-TW', '關東'], ['en', 'Guandong'], ['zh-CN', '关东']];
        for (const [language, name] of labels) {
            await page.evaluate(lang => window.footprintsAtlas.updateLanguage(lang), language);
            await hit.focus();
            assert.equal(await hit.getAttribute('aria-label'), name);
            assert.equal(await surface.locator('.footprints-region-tip').textContent(), name);
        }
        await hit.press('Enter');
        await nodeReady(dialog, culture);
        for (const [language, name] of labels) {
            await page.evaluate(lang => window.footprintsAtlas.updateLanguage(lang), language);
            assert.equal(await dialog.locator('.region-explorer-title').textContent(), name);
            assert.deepEqual(await dialog.locator('.atlas-breadcrumbs button').allTextContents(), [name]);
        }
        const cities = await dialog.locator('.region-district').evaluateAll(paths => paths.map(path => path.dataset.unit));
        assert.deepEqual(cities.sort(), [...graph.nodes[culture].children].sort());
        check(await dialog.locator('.atlas-breadcrumbs button').count() === 1, mode + ' ' + cardId + ' opens Guandong once with its city boundaries');
        if (cardId === 'china') {
            await dialog.locator(`.region-district[data-unit="${city}"]`).press('Enter');
            await nodeReady(dialog, city);
            check(await dialog.locator('.atlas-breadcrumbs button').count() === 2, mode + ' Shenyang is one step below Guandong');
            await dialog.locator('.region-explorer-close').click();
            await nodeReady(dialog, culture);
        }
        await dialog.locator('.region-explorer-close').click();
        await dialog.waitFor({ state: 'detached' });
        if (cardId === 'east-asia') await viewer.locator('.footprints-viewer-close').click();
    }
}

async function test(browser, url, mobile) {
    const mode = mobile ? 'touch' : 'desktop';
    const context = await browser.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1450, height: 1000 },
        isMobile: mobile, hasTouch: mobile, deviceScaleFactor: 1 });
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    try {
        await page.goto(url, { waitUntil: 'domcontentloaded' });
        await page.waitForFunction(() => window.footprintsRegions);
        await smallMapEntries(page, mode);
        await guandongRoute(page, mode);
        await easternGeography(page, mode);
        let dialog = await open(page, { map: 'china', view: 'cultural', region: { id: 'CHN:qingzang', visited: false } });
        const tibetEntry = graph.entryPoints['china:cultural:CHN:qingzang'];
        check(tibetEntry.start.includes('people:tibetan'), mode + ' Tibetan entry is rooted in its people level');
        if ((await dialog.getAttribute('data-hierarchy-id')) !== 'people:tibetan') await branch(dialog, 'people:tibetan');
        await nodeReady(dialog, 'people:tibetan');
        check(await dialog.getAttribute('data-hierarchy-level') === 'people', mode + ' Tibet opens an actual people-level guide');
        for (const id of ['culture:tibet-u', 'culture:tibet-tsang', 'culture:tibet-kham', 'culture:tibet-amdo'])
            check(await dialog.locator(`[data-hierarchy-target="${id}"]`).count() > 0, mode + ' Tibetan branch available: ' + id);
        await branch(dialog, 'culture:tibet-kham');
        check(await dialog.getAttribute('data-hierarchy-level') === 'culture', mode + ' Kham is the cultural middle level');
        check(await dialog.locator('.atlas-breadcrumbs [data-hierarchy-target="people:tibetan"]').count() > 0,
            mode + ' Kham retains its actual ancestry in breadcrumbs');
        check((await dialog.locator('.region-explorer-caption').textContent()).includes(graph.nodes['culture:tibet-kham'].geometryNote['zh-CN']),
            mode + ' partial cultural affiliation is explained beside the geographic envelope');
        const chamdo = Object.keys(graph.nodes).find(id => graph.nodes[id].administrativeId === '540300');
        assert(chamdo, 'Chamdo guide is indexed');
        const chamdoPath = dialog.locator(`.region-district[data-unit="${chamdo}"]`);
        check(await chamdoPath.count() === 1, mode + ' Kham has an interactive Chamdo geographic unit');
        await chamdoPath.dispatchEvent('pointerenter', { pointerType: 'mouse' });
        check((await dialog.locator('.region-note-title').textContent()).includes(graph.nodes[chamdo].title['zh-CN']),
            mode + ' entering an administrative unit displays its local notes');
        await chamdoPath.dispatchEvent('pointerleave', { pointerType: 'mouse' });
        check(/康区|康（/.test(await dialog.locator('.region-note-description').textContent()) &&
            (await dialog.locator('.region-note-source').getAttribute('href')).startsWith('https://zh.wikipedia.org/wiki/'),
            mode + ' leaving administrative units restores the cultural introduction');
        await branch(dialog, chamdo);
        check(await dialog.getAttribute('data-hierarchy-level') === 'administrative', mode + ' Kham opens the current administrative leaf');
        await dialog.locator('.admin-explorer-layout').waitFor();
        check(await dialog.locator('[data-admin-view="whole"]').count() === 1 && await dialog.locator('[data-admin-view="urban"]').count() === 1,
            mode + ' administrative leaf retains both whole-area and urban models');
        await dialog.locator('.region-explorer-close').click();
        await nodeReady(dialog, 'culture:tibet-kham');
        check(await dialog.getAttribute('data-hierarchy-level') === 'culture', mode + ' returning from a city restores Kham, not the outer map');
        await dialog.locator('.atlas-breadcrumbs [data-hierarchy-target="people:tibetan"]').click();
        await nodeReady(dialog, 'people:tibetan');
        check(await dialog.locator('[data-hierarchy-target="culture:tibet-kham"]').count() > 0, mode + ' breadcrumb returns to the people guide');
        await dialog.screenshot({ path: path.join(OUT, mode + '-tibetan-level.png') });

        const wuyue = graph.entryPoints['china:cultural:CHN:wuyue'].start[0];
        check(!graph.nodes['people:han'], mode + ' Han regions have no people-level gate');
        dialog = await open(page, { map: 'china', view: 'cultural', region: { id: 'CHN:qilu', visited: false } });
        await nodeReady(dialog, 'culture:CHN:qilu');
        check(await dialog.locator('.region-district[data-unit="admin:370800"]').count() === 1,
            mode + ' Qilu goes directly to the present-day city of Jining');
        await branch(dialog, 'admin:370800');
        await dialog.locator('.region-explorer-close').click();
        await nodeReady(dialog, 'culture:CHN:qilu');
        const shanghai = Object.keys(graph.nodes).find(id => graph.nodes[id].administrativeId === '310000');
        dialog = await open(page, { map: 'china', view: 'cultural', region: { id: 'CHN:wuyue', visited: true } });
        await nodeReady(dialog, wuyue);
        const visitedCity = dialog.locator('.region-visited-city[data-unit="310000"] .visited-city-dot');
        check(await visitedCity.count() === 1, mode + ' visited-city marks survive canonical hierarchy IDs');
        await visitedCity.click();
        await nodeReady(dialog, shanghai);
        check(await dialog.getAttribute('data-hierarchy-level') === 'administrative', mode + ' clicking a visited-city mark opens its administrative guide');
        await dialog.locator('.region-explorer-close').click();
        await nodeReady(dialog, wuyue);

        dialog = await open(page, { map: 'east-asia', view: 'overview', region: { id: 'CHN:qingzang', visited: false } });
        if ((await dialog.getAttribute('data-hierarchy-id')) !== 'people:tibetan') await branch(dialog, 'people:tibetan');
        await nodeReady(dialog, 'people:tibetan');
        check(await dialog.getAttribute('data-hierarchy-level') === 'people', mode + ' East Asia uses the same Tibetan guide as China');
        dialog = await open(page, { map: 'east-asia', view: 'overview', region: { id: 'MNG', visited: false } });
        if ((await dialog.getAttribute('data-hierarchy-id')) !== 'people:mongolic') await branch(dialog, 'people:mongolic');
        await nodeReady(dialog, 'people:mongolic');
        for (const id of ['culture:mongolia', 'culture:inner-mongolia', 'culture:buryatia', 'culture:kalmykia'])
            check(await dialog.locator(`[data-hierarchy-target="${id}"]`).count() > 0, mode + ' Mongolic cross-border branch available: ' + id);
        await branch(dialog, 'culture:buryatia');
        check(await dialog.getAttribute('data-hierarchy-level') === 'culture', mode + ' Buryatia is independently navigable');
        await dialog.locator('.region-explorer-close').click();
        await nodeReady(dialog, 'people:mongolic');

        dialog = await open(page, { hierarchyId: 'culture:sami' });
        await nodeReady(dialog, 'culture:sami');
        const samiPlate = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets/maps/regions/hierarchy-culture-sami.json'), 'utf8'));
        const nordlandPieces = samiPlate.subregions.filter(unit => unit.id === 'NO-18').map(unit => unit.path);
        const nordlandFrame = samiPlate.inset_frames.find(frame => frame.title.en === 'Nordland');
        const coordinates = nordlandPieces.join(' ').match(/-?\d+(?:\.\d+)?/g).map(Number);
        const points = coordinates.reduce((all, value, index) => index % 2 ? all : [...all, [value, coordinates[index + 1]]], []);
        const inFrame = ([x, y]) => x >= nordlandFrame.x && x <= nordlandFrame.x + nordlandFrame.width &&
            y >= nordlandFrame.y && y <= nordlandFrame.y + nordlandFrame.height;
        check(nordlandFrame && points.some(inFrame) && points.some(point => !inFrame(point)),
            mode + ' detached-region fixture contains mainland and inset pieces of one unit');
        const nordlandPath = dialog.locator('.region-district[data-unit="admin:NO-18"]');
        check(await nordlandPath.count() === 1, mode + ' split administrative geography produces one interactive unit');
        const renderedPath = await nordlandPath.getAttribute('d');
        check(nordlandPieces.every(piece => renderedPath.includes(piece)), mode + ' mainland and inset pieces are all preserved in the interactive path');
        check(await dialog.locator('.region-district-tabs [data-hierarchy-target="admin:NO-18"]').count() === 1,
            mode + ' detached pieces do not duplicate the administrative tab');
        await nordlandPath.focus();
        await nordlandPath.press('Enter');
        await nodeReady(dialog, 'admin:NO-18');
        check(await dialog.getAttribute('data-hierarchy-level') === 'administrative', mode + ' detached administrative unit remains navigable');

        dialog = await open(page, { hierarchyId: 'people:norman' });
        await nodeReady(dialog, 'people:norman');
        await branch(dialog, 'culture:norman');
        check((await dialog.locator('.region-note-description').textContent()).includes('诺曼底') &&
            (await dialog.locator('.region-note-source').getAttribute('href')).startsWith('https://zh.wikipedia.org/wiki/'),
            mode + ' European cultural branch shows its distinct sourced introduction');
        const jersey = dialog.locator('.region-district[data-unit="admin:JEY"]');
        check(await jersey.count() === 1, mode + ' Norman cultural plate includes its Channel Island administrative geometry');
        await jersey.focus();
        await jersey.press('Enter');
        await nodeReady(dialog, 'admin:JEY');
        check(await dialog.getAttribute('data-hierarchy-level') === 'administrative', mode + ' European culture enters its cross-border administrative leaf');

        for (const country of ['USA', 'MEX']) {
            const entry = graph.entryPoints[`europe_usa:overview:${country}`];
            check(entry.skipPeople && !entry.people.length, mode + ' ' + country + ' has no ethnicity gate');
            dialog = await open(page, { map: 'euro-usa', view: 'overview', region: { id: country, visited: false } });
            await nodeReady(dialog, entry.start[0]);
            check(await dialog.getAttribute('data-hierarchy-level') === 'area', mode + ' ' + country + ' opens its whole regional relief');
            await dialog.locator('.region-landscape-svg').waitFor();
            const registry = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets/maps/regions/manifest.json'), 'utf8')).regions;
            const geographicKey = `hierarchy:area:area:europe_usa:${country}`;
            const published = registry[geographicKey];
            const plate = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets/maps/regions', typeof published === 'string' ? published : published.file), 'utf8'));
            const terrain = dialog.locator('.region-landscape-svg .region-terrain-image');
            const terrainHref = await terrain.getAttribute('href');
            const expectedImage = /^(?:https?:|assets\/)/.test(plate.image) ? plate.image : 'assets/maps/regions/' + plate.image;
            check(new URL(terrainHref, url).pathname === new URL(expectedImage, url).pathname &&
                Number(await terrain.getAttribute('width')) === plate.width && Number(await terrain.getAttribute('height')) === plate.height,
                mode + ' ' + country + ' overview renders the independently repaired whole-country plate');
            check(await page.evaluate(async source => { const image = new Image(); image.src = source; await image.decode(); return image.naturalWidth >= 1200; }, terrainHref),
                mode + ' ' + country + ' whole-country terrain actually decodes');
            if (country === 'MEX') check(plate.complete_geometry_version && plate.geographic_bounds[1] < 15 && plate.geographic_bounds[2] > -87,
                mode + ' Mexico overview reaches southern Chiapas and the Yucatán rather than the former map crop');
            check(await dialog.locator('.region-district[data-unit^="culture:"]').count() > 0,
                mode + ' ' + country + ' presents local cultures on the whole relief');
            check(await dialog.locator('.atlas-breadcrumbs [data-hierarchy-target^="people:"]').count() === 0,
                mode + ' ' + country + ' does not imply an ethnic parent in the breadcrumb');
        }
        check(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 2), mode + ' hierarchy fits the viewport');
        await dialog.screenshot({ path: path.join(OUT, mode + '-mexico-cultures.png') });
        check(!errors.length, mode + ' navigation has no browser exceptions: ' + errors.join('; '));
    } finally { await context.close(); }
}

(async () => {
    fs.mkdirSync(OUT, { recursive: true });
    const { server, url } = await serve();
    const browser = await chromium.launch({ headless: true });
    try { await test(browser, url, false); await test(browser, url, true); }
    finally { await browser.close(); await new Promise(resolve => server.close(resolve)); }
    console.log(`${checks} cultural hierarchy UI checks passed.`);
})().catch(error => { console.error(error); process.exitCode = 1; });
