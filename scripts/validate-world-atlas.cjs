'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE_PATH||'playwright');
const {serve}=require('./validate-admin-explorer.cjs');
const out=path.resolve(__dirname,'../.render-work/world-validation');

async function run(browser,url,mobile){
    const mode=mobile?'mobile':'desktop';
    const context=await browser.newContext({viewport:mobile?{width:390,height:844}:{width:1450,height:1000},hasTouch:mobile,isMobile:mobile});
    const page=await context.newPage(),errors=[],requested=new Set();
    page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>requested.add(r.url().split('?')[0].split('/').pop()));
    page.on('console',m=>{if(m.type()==='warning' && /atlas/i.test(m.text()))console.log(m.text());});
    page.setDefaultTimeout(30000);
    async function ready(id){
        const dialog=page.locator('.region-explorer[open]');
        await dialog.locator('.region-explorer-title').waitFor();
        if(id)try{await page.waitForFunction(id=>document.querySelector('.region-explorer[open]')?.dataset.hierarchyId===id,id);}
        catch(e){throw new Error('Expected '+id+'; saw '+await dialog.getAttribute('data-hierarchy-id')+' '+(await dialog.innerText()).slice(0,160)+' '+errors.join(' '),{cause:e});}
        await dialog.locator('.region-load-status').waitFor({state:'detached'});
        return dialog;
    }
    try{
        await page.goto(url,{waitUntil:'domcontentloaded'});
        await page.locator('.lang-btn[data-lang="zh-CN"]').click();
        if(await page.locator('#sectionDrawerToggle').count()){
            await page.locator('#sectionDrawerToggle').click();
            await page.locator('#sectionDrawer [data-portal-id="footprints"]').click();
        }else await page.evaluate(()=>openPortalPanel(portalDefinitions.find(p=>p.id==='footprints')));
        const world=page.locator('[data-atlas-card="world"]'), east=page.locator('[data-atlas-card="east-asia"]');
        const all=page.locator('.footprints-map-card');
        await all.first().waitFor();
        assert.equal(await all.count(),4);
        await east.scrollIntoViewIfNeeded();
        await east.locator('.footprints-preview-hits').waitFor();
        await page.mouse.move(0,0);
        for(const card of [east,page.locator('[data-atlas-card="euro-usa"]'),world]){
            const overlay=card.locator('.footprints-travel-overlay');
            assert.equal(await overlay.count(),1);
            assert(await overlay.evaluate(el=>getComputedStyle(el).backgroundImage.includes('repeating-linear-gradient') && getComputedStyle(el).maskImage.includes('travel-mask') && getComputedStyle(el).pointerEvents==='none'));
        }
        await east.screenshot({path:path.join(out,mode+'-east-idle.png')});
        await world.scrollIntoViewIfNeeded();await world.locator('[data-hit-view="overview"]').waitFor();
        assert(!requested.has('world-detail-hits.json'),'world province boundaries must load on demand');
        for(const code of ['RUS','PRK','LAO','PHL','SYR','UKR','MEX','BTN','VAT','CUB','HTI','SDN']){
            const hit=world.locator('[data-region-id="world-country:'+code+'"]');
            assert((await hit.getAttribute('class')).includes('is-restricted'));
            assert((await hit.getAttribute('aria-label')).includes('个人旅行地图'));
        }
        for(const code of ['KOR','IND','PAK','ITA','THA','PER','BRA','CYP','SRB','MDA','GEO','IDN','GRD']){
            assert(!(await world.locator('[data-region-id="world-country:'+code+'"]').getAttribute('class')).includes('is-restricted'),code);
        }
        for(const [slug,code] of [['kashmir','IND'],['kashmir','PAK'],['thai-deep-south','THA'],['transnistria','MDA']]){
            const area=world.locator('[data-region-id="world-travel:'+slug+':world-country:'+code+'"]');
            assert((await area.getAttribute('class')).includes('is-restricted'));
            assert.equal(await area.getAttribute('data-territory'),await world.locator('[data-region-id="world-country:'+code+'"]').getAttribute('data-territory'));
        }
        const circleMarkers='.footprints-travel-locator, .footprints-travel-pin, [data-travel-pin]';
        assert.equal(await all.locator(circleMarkers).count(),0);
        const sheet=page.locator('.atlas-travel-policy[open]'), select=sheet.locator('select');
        await world.locator('.footprints-travel-key').click();
        for(const code of ['IND','PAK','ITA','GRD','THA','PER','BRA'])assert.equal(await select.locator('option[value="'+code+'"]').count(),0);
        await select.selectOption('kashmir');
        assert((await sheet.locator('[data-reason="division"]').innerText()).includes('拉达克'));
        await select.selectOption('costa-rica-hotspots');
        assert.equal(await sheet.locator('[data-reason="reports"] a').count(),2);
        await select.selectOption('CUB');
        assert((await sheet.locator('[data-reason="esta"]').innerText()).includes('2021-01-12'));
        assert((await sheet.locator('[data-reason="esta"] a').getAttribute('href')).includes('cbp.gov'));
        await select.selectOption('BTN');
        assert.equal(await sheet.locator('[data-reason="diplomacy"] a').count(),2);
        for(const [lang,fragment] of [['zh-TW','尚未建立正式外交關係'],['en','formal diplomatic relations'],['zh-CN','尚未建立正式外交关系']]){
            await page.evaluate(l=>window.footprintsAtlas.updateLanguage(l),lang);
            assert.equal(await select.inputValue(),'BTN');
            assert((await sheet.locator('[data-reason="diplomacy"]').innerText()).includes(fragment));
        }
        await sheet.locator('button').first().click();
        await page.mouse.move(0,0);await world.screenshot({path:path.join(out,mode+'-world-idle.png')});
        for(const [lang,name] of [['en','Brazil'],['zh-TW','巴西'],['zh-CN','巴西']]){
            await page.evaluate(l=>window.footprintsAtlas.updateLanguage(l),lang);
            assert.equal(await world.locator('[data-region-id="world-country:BRA"]').getAttribute('aria-label'),name);
        }
        await world.locator('[data-hit-view="overview"] [data-region-id="gaza"]').press('Enter');
        let dialog=await ready('world:gaza');
        assert.equal(await dialog.locator('.region-explorer-title').textContent(),'加沙地带');
        assert.equal(await dialog.locator('.region-district').count(),5);
        assert.equal(await dialog.locator('.region-travel-restriction').count(),1);
        await dialog.locator('.region-wikipedia[data-wikipedia]').waitFor();
        assert((await dialog.locator('.region-note-source').getAttribute('href')).startsWith('https://zh.wikipedia.org/wiki/'));
        await dialog.locator('.region-explorer-close').click();
        await dialog.waitFor({state:'detached'});
        await world.locator('[data-region-id="world-country:BRA"]').press('Enter');
        dialog=await ready('world:BRA');
        assert.equal(await dialog.locator('.region-district').count(),5);
        await dialog.locator('.region-travel-key').click();await select.waitFor();
        assert.equal(await select.inputValue(),'brazil-borders');assert.equal(await sheet.locator('[data-reason="reports"] a').count(),1);
        await sheet.screenshot({path:path.join(out,mode+'-travel-sources.png')});
        await sheet.locator('button').first().click();
        await dialog.locator('.region-explorer-close').click();
        await world.locator('[data-region-id="world-travel:kashmir:world-country:IND"]').press('Enter');
        dialog=await ready('world:IND');
        assert.equal(await dialog.locator('.region-travel-restriction').count(),1);
        await dialog.screenshot({path:path.join(out,mode+'-kashmir-india.png')});
        await dialog.locator('.region-district-tabs [data-unit="@north"]').click();
        dialog=await ready('world:IND/@north');
        assert.equal(await dialog.locator('.region-district').count(),5);
        await page.waitForFunction(()=>[...document.querySelectorAll('.region-explorer[open] .region-map-photo img, .region-explorer[open] .region-note-photo img')].some(image=>image.naturalWidth>0));
        await dialog.locator('.region-district-tabs [data-unit="IND-20012"]').click();
        await dialog.locator('[data-admin-view="urban"]').waitFor();
        assert.equal(await dialog.locator('[data-admin-view]').count(),2);
        assert.equal(await dialog.locator('.region-travel-restriction').count(),2);
        await dialog.locator('.admin-model-toggle').first().click();
        await dialog.locator('.admin-terrain-canvas[data-vertices]').first().waitFor();
        assert(Number(await dialog.locator('.admin-terrain-canvas').first().getAttribute('data-vertices'))>10);
        await dialog.locator('.region-explorer-close').click();dialog=await ready('world:IND/@north');
        await dialog.locator('.region-district-tabs [data-unit="IND-3249"]').click();
        await dialog.locator('[data-admin-view="urban"]').waitFor();
        assert.equal(await dialog.locator('.region-travel-restriction').count(),0);
        await dialog.locator('.region-explorer-close').click();dialog=await ready('world:IND/@north');
        await dialog.locator('.region-explorer-close').click();dialog=await ready('world:IND');
        await dialog.locator('.region-explorer-close').click();
        await world.locator('[data-map-action="toggle-view"]').click();
        const units=world.locator('[data-hit-view="detail"]');await units.waitFor();
        assert(await units.locator('path').count()>4800);
        assert(requested.has('world-detail-hits.json'));
        const papua=units.locator('[data-region-id="world-unit:IDN-558"]');
        assert(!(await papua.getAttribute('class')).includes('is-restricted'));
        await units.locator('[data-region-id="world-travel:papuan-highlands:world-unit:IDN-558"]').press('Enter');
        dialog=page.locator('.region-explorer[open]');
        await dialog.locator('[data-admin-view="urban"]').waitFor();
        assert.equal(await dialog.locator('[data-admin-view="whole"] .region-travel-restriction').count(),1);
        assert.equal(await dialog.locator('[data-admin-view="urban"] .region-travel-restriction').count(),0);
        await dialog.locator('.region-explorer-close').click();
        if(await dialog.isVisible())await dialog.locator('.region-explorer-close').click();
        await world.locator('.footprints-map-open').click();
        const viewer=page.locator('.footprints-map-viewer[open]');
        await viewer.locator('.footprints-travel-overlay').waitFor({state:'attached'});
        await viewer.locator('[data-atlas-view="detail"]').waitFor();
        await viewer.locator('[data-map-action="zoom-in"]').click();
        assert.equal(await viewer.locator('.footprints-travel-overlay').count(),1);
        assert.equal(await viewer.locator(circleMarkers).count(),0);
        await viewer.locator('.footprints-viewer-close').click();
        await page.locator('[data-atlas-card="euro-usa"] .footprints-map-open').click();
        await viewer.locator('[data-region-id="gaza"] .footprints-city-hit').first().waitFor({state:'attached'});
        assert.equal(await viewer.locator(circleMarkers).count(),0);
        await viewer.locator('.footprints-viewer-close').click();
        assert.deepEqual(errors,[]);
        console.log(mode+': local and national markings, multilingual sources, Kashmir and Punjab drill-down, dual models, lazy provinces and zoom passed.');
    }finally{await context.close();}
}
(async()=>{fs.mkdirSync(out,{recursive:true});const {server,url}=await serve();
    const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader']});
    try{await run(browser,url,false);await run(browser,url,true);}finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1;});
