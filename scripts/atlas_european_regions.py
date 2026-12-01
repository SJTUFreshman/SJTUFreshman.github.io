"""Regional landscapes for the European country plates with subnational coverage.

The member lists are contemporary geographic anchors. Higher resolution cultural
footprints can cross them and are clipped independently in the regional baker.
"""
TRADITIONS = {
    'DEU': ('https://www.germany.travel/en/cities-culture/unesco-world-heritage.html', [
        ('north-sea','North Sea coast and Hanseatic towns','北海沿岸与汉萨诸城','The tidal coast and its ports link seafaring, Hanseatic trade and Low German speech.','潮汐海岸与港口把航海、汉萨商路和低地德语联系在一起。',['DEU-1579','DEU-1576','DEU-1575','DEU-1578']),
        ('baltic-coast','Mecklenburg and Western Pomerania','梅克伦堡与西波美拉尼亚','Brick Gothic towns and harbour settlements line the southern Baltic coast.','波罗的海南岸的港镇保存着砖砌哥特式建筑和沿海商路的痕迹。',['DEU-3488']),
        ('rhineland','Rhineland and Westphalia','莱茵兰与威斯特法伦','The Rhine and Ruhr connect cathedral cities, wine terraces and industrial towns.','莱茵河和鲁尔河串起教堂城市、葡萄梯田与工业城镇。',['DEU-1580','DEU-1581','DEU-1572','DEU-1574']),
        ('elbe','Elbe and Havel lands','易北河与哈弗尔河流域','Saxony, Brandenburg and Berlin grew around river crossings, courts and trading towns.','萨克森、勃兰登堡与柏林的城镇沿易北河、哈弗尔河及旧商路发展。',['DEU-1601','DEU-3487','DEU-1600','DEU-1599'])]),
    'FRA': ('https://www.france.fr/en/destinations/', [
        ('picardy-flanders','Picardy and French Flanders','皮卡第与法属佛兰德斯','Belfries and cathedral towns connect the old Flemish and Picard landscapes of northern France.','法国北部的市镇钟楼与主教座堂连接着佛兰德斯和皮卡第的历史城镇。',['FRA:Hauts-de-France']),
        ('burgundy','Burgundy and Franche-Comté','勃艮第与弗朗什孔泰','Vineyards, abbeys and the salt towns of the Jura connect these neighbouring regions.','葡萄园、修道院与汝拉山麓的盐业城镇，记录了两地长期的交流。',['FRA:Bourgogne-Franche-Comté']),
        ('corsica','Corsica','科西嘉','The mountain villages of Corsica are associated with Corsican speech and multipart singing.','科西嘉岛的山地村庄保存着科西嘉语和多声部歌唱传统。',['FRA:Corse']),
        ('loire','Loire Valley','卢瓦尔河谷','The middle Loire connects châteaux, vineyard villages and river ports.','卢瓦尔河中游串起城堡、葡萄酒村与河港。',['FRA:Centre-Val de Loire']),
        ('paris-basin','Paris and its hinterland','巴黎与法兰西岛','The Seine and its tributaries connect the capital to market towns, royal residences and farming villages.','塞纳河及其支流把巴黎与周围的集镇、王室居所和农庄连在一起。',['FRA:Île-de-France'])]),
    'ITA': ('https://www.italia.it/en', [
        ('alpine-italy','Alpine valleys','阿尔卑斯山谷','Alpine passes connect French, German, Ladin and Italian-speaking valleys.','穿越阿尔卑斯山的山口联系着法语、德语、拉丁语族中的拉定语以及意大利语山谷。',["ITA:Valle d'Aosta",'ITA:Trentino-Alto Adige']),
        ('po-valley','Po Valley','波河流域','Canals and market towns connect the Lombard and Emilian plains on either side of the Po.','运河与集镇联系着波河两岸的伦巴第平原和艾米利亚平原。',['ITA:Lombardia','ITA:Emilia-Romagna']),
        ('liguria','Liguria','利古里亚','Genoa and the ports of the Ligurian coast developed long-distance maritime and mercantile traditions.','热那亚与利古里亚沿岸港镇有悠久的远洋航运与经商传统。',['ITA:Liguria']),
        ('central-apennines','Central Apennines','亚平宁中部','Shepherds’ routes linked upland villages to the Adriatic lowlands and the older pilgrimage towns of central Italy.','牧道把中部的山村与亚得里亚海低地、古老的朝圣城镇连在一起。',['ITA:Marche','ITA:Abruzzo','ITA:Molise','ITA:Umbria']),
        ('rome','Rome and Latium','罗马与拉丁姆','Rome grew on the Tiber. Its ancient roads radiate through the towns, hills and volcanic lakes of Latium.','罗马位于台伯河畔，古道从城中延伸到拉丁姆的城镇、丘陵和火山湖。',['ITA:Lazio']),
        ('mezzogiorno','Southern mainland Italy','意大利南部','Naples and the southern ports connect Mediterranean trade with the inland villages of the Apennines.','那不勒斯和南部港口把地中海商路与亚平宁山地的村镇联系起来。',['ITA:Apulia','ITA:Basilicata','ITA:Calabria','ITA:Campania'])]),
    'GBR': ('https://www.visitbritain.com/en/destinations', [
        ('north-england','Northern England','英格兰北部','Yorkshire, Northumbria and the north-western counties preserve distinct local speech, maritime histories and industrial traditions.','约克郡、诺森布里亚与西北诸郡的地方口音、港口历史和工业传统各具特色。',['GBR:North West','GBR:North East','GBR:Yorkshire and the Humber']),
        ('midlands','Midlands','英格兰中部','Market towns, metalworking, pottery and the canal network shaped the English Midlands.','集镇、金属加工、陶业与运河网络塑造了英格兰中部的地方生活。',['GBR:West Midlands','GBR:East Midlands']),
        ('east-anglia','East Anglia and the eastern counties','东盎格利亚与东部诸郡','The Fens, wool towns and North Sea ports trace the eastern counties’ long connections with continental Europe.','东部诸郡的沼泽低地、羊毛集镇与北海港口保存着跨海贸易的历史。',['GBR:East']),
        ('west-country','West Country','英格兰西部','The West Country stretches from the Bristol Channel to the south-western peninsula, including Cornwall with its own language and traditions.','从布里斯托尔湾到西南半岛，西部诸郡连接着康沃尔等保有自身语言和传统的地区。',['GBR:South West']),
        ('thames','London and the South East','伦敦与英格兰东南部','London’s river port, the Thames valley and the Channel ports form a long-connected network of market towns and routes.','伦敦河港、泰晤士河谷与英吉利海峡港口，长期由水运和市集联系起来。',['GBR:South East','GBR:Greater London'])]),
}
