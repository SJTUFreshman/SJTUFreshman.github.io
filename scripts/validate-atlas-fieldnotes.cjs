'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const {serve} = require('./validate-admin-explorer.cjs');
const output = path.resolve(__dirname,'../.render-work/world-validation');

async function run(browser,url,mobile) {
    const mode=mobile?'mobile':'desktop',size=mobile?{width:390,height:844}:{width:1450,height:1000};
    const ctx=await browser.newContext({viewport:size,isMobile:mobile,hasTouch:mobile});
    const page=await ctx.newPage(),errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    async function open(id,language='zh-CN') {
        await page.evaluate(({id,language})=>window.footprintsRegions.open({hierarchyId:id,language}),{id,language});
        const dialog=page.locator('.region-explorer[open]');
        await dialog.locator('.region-wikipedia[data-wikipedia]').first().waitFor();
        return dialog;
    }
    async function close(dialog) {
        await dialog.locator('.region-explorer-close').click();
        await dialog.waitFor({state:'detached'});
    }
    try{
        await page.goto(url,{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.footprintsRegions);
        fs.mkdirSync(output,{recursive:true});
        let d=await open('culture:CHN:qilu');
        assert.match(await d.locator('.region-note-source').getAttribute('href'),/zh\.wikipedia\.org/);
        assert.match(await d.locator('.region-note-description').innerText(),/齐鲁文化/);await close(d);
        d=await open('people:turkic');assert.equal(await d.locator('.region-explorer-title').textContent(),'新疆');
        assert.equal(await d.locator('.region-district-tabs [data-unit="culture:tuva"]').count(),0);await close(d);
        d=await open('culture:CHN:taiwan');
        assert.equal(await d.locator('.region-inset-frame').count(),0);
        assert.equal(await d.locator('.region-offshore-label').count(),2);
        assert((await d.locator('.region-neighbour-land').count())>0);
        await page.mouse.move(0,0);
        await d.locator('.region-explorer-layout').screenshot({path:path.join(output, mode+'-taiwan.png')});
        await d.getByRole('button',{name:'台湾海峡',exact:true}).click();
        assert.equal(await d.locator('.region-offshore-label').count(),0);
        if (!mobile) await d.locator('.region-explorer-layout').screenshot({path:path.join(output,'desktop-strait.png')});
        const kinmen=d.locator('.region-district-tabs [data-unit="admin:TW-KIN"]');
        await kinmen.click();
        await d.locator('.admin-explorer-layout').waitFor();
        await d.locator('.region-wikipedia[data-wikipedia]').waitFor();
        assert.match(await d.locator('.region-note-description').textContent(),/金门/);
        assert((await d.locator('[data-admin-view="whole"] .region-neighbour-land').count())>0);
        if (!mobile) await d.locator('[data-admin-view="whole"]').screenshot({path:path.join(output,'desktop-kinmen.png')});
        await d.locator('[data-admin-view="whole"] .admin-model-toggle').click();
        await d.locator('canvas[data-rendered="true"]').waitFor();
        await d.locator('.region-explorer-close').click();await close(d);
        d=await open('people:vietnamese');
        assert.equal(await d.locator('.region-inset-frame').count(),0);
        assert.match(await d.locator('.region-note-description').innerText(),/越南/);
        await close(d);
        d=await open('culture:CHN:qilu','en');
        assert.match(await d.locator('.region-note-source').getAttribute('href'),/en\.wikipedia\.org/);
        await close(d);assert.deepEqual(errors,[]);
        console.log(mode+' passed. Sourced Qilu and Vietnam, Xinjiang, same-scale islands, strait view, Kinmen coast and 3D.');
    } finally {await ctx.close();}
}

(async()=>{
    const {server,url}=await serve();
    const browser=await chromium.launch({headless:true,args:['--enable-unsafe-swiftshader']});
    try{await run(browser,url,false);await run(browser,url,true);} finally {await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1;});
