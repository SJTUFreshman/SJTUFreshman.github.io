const copy = {
    en: {
        title:'Travel markings', choose:'Country or territory', close:'Close', asOf:'Reviewed', loading:'Loading sources…', retry:'Reload sources',
        lead:'Select a marked place to see its geographic extent and sources.',
        coverage:'Country-wide coverage', coverageNote:'The linked country guidance documents widespread armed violence or organized crime.',
        personal:'On the owner’s personal list', personalNote:'The owner selected this destination individually.',
        gang:'Gang-related killings', gangNote:'UNODC recorded {rate} killings linked to organized criminal groups or gangs per 100,000 people in {year}. This map uses a threshold of 3.',
        coercion:'Entrenched criminal groups and extortion', coercionNote:'The 2025 index scores extortion {extortion}/10, mafia-style groups {mafia}/10, criminal networks {networks}/10 and the highest drug market of the three assessed here {drug}/10. The map includes extortion scores of 7 or above alongside either mafia-style groups at 8 or above, or a drug market at 9 and networks at 7 or above.',
        markets:'Organized crime and a high homicide rate', marketsNote:'The 2025 index scored mafia-style groups {mafia}/10 and the highest of the heroin, cocaine and synthetic drug markets {drug}/10. The overall homicide rate was {rate} per 100,000 in {year}. The map uses an overall rate of at least 10 and either a group score of 7 or a drug-market score of 8.',
        conflict:'Ongoing armed conflict', conflictNote:'War WATCH records an ongoing non-international armed conflict on this territory.',
        reports:'Documented violent organized crime', events:'Recent domestic armed fighting', eventsNote:'UCDP’s preliminary event records identify {deaths} battle deaths for one domestic conflict pair in January–October 2026. The most recent recorded event for that pair was on {last}.',
        division:'Armed territorial standoff', divisionNote:'The map includes this destination because of armed territorial division, occupation or a monitored ceasefire line.',
        esta:'US Visa Waiver Program', estaNote:'For travelers otherwise eligible for ESTA, presence here on or after {since} usually requires applying for a US visa. Limited exceptions apply.',
        diplomacy:'Diplomatic relations with the PRC', diplomacyNote:'This state and the People’s Republic of China have no formal diplomatic relations. The comparison covers UN members and the two UN observer states.',
        unodc:'UNODC homicide data', index:'Global Organized Crime Index', cbp:'US Customs and Border Protection', mfa:'PRC Ministry of Foreign Affairs', bhutan:'China–Bhutan relations', war:'Geneva Academy · War WATCH', evidence:'Source', unavailable:'The sources could not be loaded.'
    },
    'zh-CN': {
        title:'红色斜线的依据', choose:'国家或地区', close:'关闭', asOf:'核对日期', loading:'正在载入来源…', retry:'重新加载',
        lead:'选择一个标红的地点，可以查看斜线覆盖的范围和依据。',
        coverage:'全国标记的依据', coverageNote:'所引国别资料记录了广泛分布的武装暴力或有组织犯罪。',
        personal:'个人指定避访', personalNote:'这个地点由地图作者单独列入。',
        gang:'有组织犯罪或帮派相关凶杀', gangNote:'联合国毒罪办记录，{year} 年每十万人中有 {rate} 人死于有组织犯罪或帮派相关凶杀。本图从每十万人 3 人起标记。',
        coercion:'黑帮或毒品网络与勒索活动', coercionNote:'2025 年指数中，勒索得分 {extortion}/10，黑帮型组织 {mafia}/10，犯罪网络 {networks}/10，海洛因、可卡因及合成毒品交易中的最高分为 {drug}/10。本图取勒索至少 7 分，同时黑帮型组织至少 8 分，或毒品交易至少 9 分且犯罪网络至少 7 分。',
        markets:'有组织犯罪指标与凶杀率均高', marketsNote:'2025 年指数中，黑帮型组织得分 {mafia}/10，海洛因、可卡因及合成毒品交易中的最高分为 {drug}/10。{year} 年总体凶杀率为每十万人 {rate} 人。本图取总体凶杀率至少 10，且黑帮型组织至少 7 分或上述毒品交易至少 8 分。',
        conflict:'境内有持续的武装冲突', conflictNote:'日内瓦学院记录，该地有仍在持续的非国际性武装冲突。',
        reports:'已记录的有组织暴力犯罪', events:'近期境内有武装交战', eventsNote:'乌普萨拉大学的初步事件数据记录，2026 年 1 至 10 月，同一对国内交战方的战斗相关死亡人数估计为 {deaths} 人。该组最近一次事件为 {last}。',
        division:'武装分治或领土对峙', divisionNote:'该地涉及由武装力量维持的分治、占领或受监测的停火线。',
        esta:'到访记录影响美国免签资格', estaNote:'原本符合 ESTA 免签条件的旅客，自 {since} 起到访或停留过此地，通常需要另行申请美国签证。规定设有少数例外。',
        diplomacy:'与中华人民共和国未建交', diplomacyNote:'该国与中华人民共和国尚未建立正式外交关系。核对范围为联合国会员国及两个观察员国。',
        unodc:'联合国毒罪办凶杀统计', index:'全球有组织犯罪指数', cbp:'美国海关与边境保护局', mfa:'中国外交部建交国家一览表', bhutan:'中国同不丹的关系', war:'日内瓦学院 War WATCH', evidence:'资料来源', unavailable:'资料暂时无法载入。'
    },
    'zh-TW': {
        title:'紅色斜線的依據', choose:'國家或地區', close:'關閉', asOf:'核對日期', loading:'正在載入來源…', retry:'重新載入',
        lead:'選擇一個標紅的地點，可以查看斜線涵蓋的範圍和依據。',
        coverage:'全國標記的依據', coverageNote:'所引國別資料記錄了廣泛分布的武裝暴力或有組織犯罪。',
        personal:'個人指定避訪', personalNote:'這個地點由地圖作者單獨列入。',
        gang:'組織犯罪或幫派相關凶殺', gangNote:'聯合國毒品和犯罪問題辦公室記錄，{year} 年每十萬人中有 {rate} 人死於組織犯罪或幫派相關凶殺。本圖從每十萬人 3 人起標記。',
        coercion:'黑幫或毒品網絡與勒索活動', coercionNote:'2025 年指數中，勒索得分 {extortion}/10，黑幫型組織 {mafia}/10，犯罪網絡 {networks}/10，海洛因、古柯鹼及合成毒品交易中的最高分為 {drug}/10。本圖取勒索至少 7 分，同時黑幫型組織至少 8 分，或毒品交易至少 9 分且犯罪網絡至少 7 分。',
        markets:'組織犯罪指標與凶殺率均高', marketsNote:'2025 年指數中，黑幫型組織得分 {mafia}/10，海洛因、古柯鹼及合成毒品交易中的最高分為 {drug}/10。{year} 年總體凶殺率為每十萬人 {rate} 人。本圖取總體凶殺率至少 10，且黑幫型組織至少 7 分或上述毒品交易至少 8 分。',
        conflict:'境內有持續的武裝衝突', conflictNote:'日內瓦學院記錄，該地有仍在持續的非國際性武裝衝突。',
        reports:'有記錄的組織暴力犯罪', events:'近期境內有武裝交戰', eventsNote:'烏普薩拉大學的初步事件資料記錄，2026 年 1 至 10 月，同一對國內交戰方的戰鬥相關死亡人數估計為 {deaths} 人。該組最近一次事件為 {last}。',
        division:'武裝分治或領土對峙', divisionNote:'該地涉及由武裝力量維持的分治、占領或受監測的停火線。',
        esta:'到訪紀錄影響美國免簽資格', estaNote:'原本符合 ESTA 免簽條件的旅客，自 {since} 起到訪或停留過此地，通常需要另行申請美國簽證。規定設有少數例外。',
        diplomacy:'與中華人民共和國未建交', diplomacyNote:'該國與中華人民共和國尚未建立正式外交關係。核對範圍為聯合國會員國及兩個觀察員國。',
        unodc:'聯合國毒品和犯罪問題辦公室凶殺統計', index:'全球組織犯罪指數', cbp:'美國海關及邊境保衛局', mfa:'中國外交部建交國家一覽表', bhutan:'中國與不丹的關係', war:'日內瓦學院 War WATCH', evidence:'資料來源', unavailable:'資料暫時無法載入。'
    }
};

let loading;
let active;
function element(tag, text, className) {
    const el=document.createElement(tag);
    if (text) el.textContent=text;
    if (className) el.className=className;
    return el;
}
const links = {
    gang:[['unodc','gang']], markets:[['index','markets'],['unodc','gang']], coercion:[['index','markets']], esta:[['cbp','esta']], diplomacy:[['mfa','diplomacy']]
};
function reasons(list, code, policy, words) {
    const entries=policy.entries[code].reasons;
    list.replaceChildren();
    for (const key of ['coverage','gang','markets','coercion','reports','conflict','events','division','esta','diplomacy','personal']) {
        const record=entries[key];
        if (!record) continue;
        const item=element('li');
        item.dataset.reason=key;
        const note=record.note?.[active.lang] || words[key+'Note'];
        item.append(element('h4',words[key]),element('p',note.replace(/\{(\w+)\}/g,(_,field)=>record[field])));
        const sources=(links[key]||[]).map(([label,id])=>[words[label],policy.sources[id]]);
        for (const url of [record.url,record.corroboration].filter(Boolean)) {
            const host=new URL(url).hostname.replace(/^www\./,'');
            sources.push([host==='warwatch.ch'?words.war:host,url]);
        }
        if (key==='diplomacy' && code==='BTN') sources.push([words.bhutan,policy.sources.bhutan]);
        if (key==='events') sources.push(['Uppsala Conflict Data Program',policy.sources.events]);
        for (const [label,url] of sources) {
            const a=element('a',label+' ↗');a.href=url;a.target='_blank';a.rel='noopener noreferrer';
            item.append(a);
        }
        list.append(item);
    }
}

function render() {
    if (!active) return;
    const {dialog,data,codes}=active;
    const words=copy[active.lang]||copy.en;
    const close=element('button',words.close,'travel-policy-close');close.type='button';close.onclick=()=>dialog.close();
    const heading=element('h3',words.title);heading.id='travel-policy-title';
    const header=element('header');header.append(heading,close);
    dialog.replaceChildren(header);
    if (!data) {
        dialog.append(element('p',active.error?words.unavailable:words.loading));
        if (active.error) {
            const retry=element('button',words.retry);retry.type='button';retry.onclick=()=>loadPolicy(active);dialog.append(retry);
        }
        return;
    }
    dialog.append(element('p',words.lead,'travel-policy-intro'));
    const label=element('label',words.choose);label.htmlFor='travel-policy-country';
    const select=element('select');select.id=label.htmlFor;
    const options=(codes.length?codes:Object.keys(data.entries)).filter(k=>data.entries[k]);
    const name=k=>data.entries[k].name[active.lang]||data.entries[k].name.en;
    options.sort((a,b)=>name(a).localeCompare(name(b),active.lang));
    for (const k of options) select.add(new Option(name(k),k));
    select.value=options.includes(active.selected)?active.selected:options[0];
    const list=element('ul');list.setAttribute('aria-live','polite');
    select.onchange=()=>{active.selected=select.value;reasons(list,select.value,data,words);};
    dialog.append(label,select,list,element('footer',words.asOf+' · '+data.asOf));
    if (select.value) select.onchange();
}
async function loadPolicy(session) {
    session.error=false;render();
    try {
        loading ||= fetch('assets/maps/relief/travel-policy.json?v='+encodeURIComponent(session.version)).then(r=>{
            if (!r.ok) throw new Error('Travel sources '+r.status);
            return r.json();
        }).catch(e=>{loading=null;throw e;});
        session.data=await loading;
    } catch { session.error=true; }
    if (active===session) {
        render();
        if (!session.dialog.contains(document.activeElement)) session.dialog.querySelector('select, button')?.focus({preventScroll:true});
    }
}
export function show(codes,lang,trigger,version) {
    if (active?.dialog.open) return;
    const dialog=element('dialog',null,'atlas-travel-policy');
    dialog.setAttribute('aria-labelledby','travel-policy-title');
    const session={dialog,codes:codes||[],lang,version,selected:codes?.[0],data:null};
    active=session;
    dialog.addEventListener('keydown',event=>event.stopPropagation());
    dialog.addEventListener('click',event=>{if(event.target===dialog && (event.offsetX<0||event.offsetY<0||event.offsetX>dialog.clientWidth||event.offsetY>dialog.clientHeight)) dialog.close();});
    dialog.addEventListener('close',()=>{dialog.remove();if(active===session) active=null;if(trigger?.isConnected) trigger.focus({preventScroll:true});},{once:true});
    document.body.append(dialog);render();dialog.showModal();loadPolicy(session);
}
export function setLanguage(lang) {
    if (active) {active.lang=lang;render();}
}
