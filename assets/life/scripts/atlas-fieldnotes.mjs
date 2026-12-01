// Resolve the selected geography to an archived Wikipedia introduction in the reader's language.
export function bucket(key) {
    return new TextEncoder().encode(key).reduce((sum, byte) => sum + byte, 0) % 64;
}
export function articleKey(item) {
    let key = String(item.wikiKey || item.hierarchyId || item.hierarchyNode || item.content_id || item.unitId || item.id);
    if (key.startsWith('area:')) key = key.split(':').slice(2).join(':');
    key = key.replace(/^(?:china|east_asia|europe_usa):(?:cultural|overview|detail):/, '');
    return key.replace(/^(?:admin:|culture:(?=(?:CHN|KOR|JPN):))/, '');
}
function book(key) {
    if (key.startsWith('world:')) {
        const [code, local = '@'] = key.slice(6).split('/');
        return ['world/' + code, local];
    }
    return [String(bucket(key)), key];
}
export async function wikipedia(key, fallback, language, load) {
    for (const id of new Set([key, fallback])) {
        if (!id) continue;
        const [file, name] = book(id);
        const data = await load('assets/maps/encyclopedia/' + file + '.json');
        const ref = data.entries[name];
        if (!ref) continue;
        const [edition, title, simplified, traditional, titleCN, titleTW] = data.pages[ref[language === 'en' ? 0 : 1]];
        return { edition, title: (language==='zh-TW' ? titleTW : titleCN) || title, text: language === 'zh-TW' && traditional ? traditional : simplified,
            url: 'https://' + edition + '.wikipedia.org/wiki/' + encodeURIComponent(title.replaceAll(' ', '_')) };
    }
}
export async function neighbours(view, load) {
    if (view.context || !view.image || view.image.startsWith('data:')) return;
    const key = view.image.split('/').pop().replace(/\.webp$/, '');
    view.context = (await load('assets/maps/neighbours/' + bucket(key) + '.json'))[key] || [];
}
