# 足迹地图的地域层级与验收

三张地图共用 `assets/maps/hierarchy/manifest.json`。地图中的一个区域是导览入口；民族／族群、文化地域和现行行政单元是不同层次，不能仅通过更改标题把同一行政区域重复展示三次。

## 分层约定

- `people`：按历史、语言和文化联系组织的族群导览。一个族群可以跨越多张地图和多个国家。
- `culture`：具有自身介绍的文化地域。文化关系可能交错，同一行政单元允许有多个文化上级。
- `administrative`：继续进入现行行政单元。已有城市模型保留整个行政单元和主城区两个视图。
- 美国、墨西哥使用文化地域 → 行政单元，不插入族群层。
- 每块可点击的地图区域由 `entryPoints` 指向一张实际地形图。汉地直接进入齐鲁、吴越等文化区，再进入城市。西藏、蒙古、日本、琉球和韩国等地域先展示内部文化区。三张地图共用这些节点和三语地名。

行政轮廓只能作为定位文化地域的参考。使用完整行政单元来定位部分文化分布时，节点需要 `membershipKind: "administrative-envelope"` 和三语 `geometryNote`，界面也必须展示这个说明。该范围不意味着全体居民具有同一种族群身份，不意味着排他的文化领土，也不是精确的文化分界线。

## 重点资料核对

藏地的前藏、后藏、阿里、康、安多等历史文化分区与现行行政区并不一一重合。康区跨越昌都、甘孜、迪庆等行政单元；图示可以以这些行政区域作为进入地点的入口，但不能把行政边界直接称为康区的精确边界。资料见[弗吉尼亚大学藏地文化地域资料](https://texts.mandala.library.virginia.edu/text/cultural-regions-tibet)和[Treasury of Lives 地图说明](https://treasuryoflives.org/aboutmaps)。

不丹、锡金、拉达克和尼泊尔喜马拉雅地区与藏文化存在联系，仍应保留各自社区和身份。不丹政府项目资料区分西部／北部宁洛、东部夏却、南部洛昌等社区，因此不能将不丹全部人口概括为藏族。资料见[不丹项目环境与社会影响评估](https://bhutangcf.gov.bt/wp-content/uploads/2024/10/ESIA_Mangchukha_final.pdf)。

布里亚特和卫拉特／卡尔梅克的蒙古语族联系应在跨境导览中体现；布里亚特共和国并不覆盖全部布里亚特社区，名称也不代表人口占绝对多数。图瓦使用突厥语族语言，应作为有蒙古文化联系的邻区保留独立归属。资料见[夏威夷大学 ELCat 布里亚特语](https://elcat.colo.hawaii.edu/lang/4012?hl=en)、[奥地利科学院卫拉特／卡尔梅克资料](https://www.oeaw.ac.at/de/vlach/collections/oirat-kalmyk)和[那不勒斯东方大学《Mongolic Elements in Tuvan》](https://unora.unior.it/handle/11574/203586)。

## 验收

在仓库根目录运行以下检查。

```sh
python scripts/validate-cultural-hierarchy.py
node scripts/validate-cultural-hierarchy-ui.cjs
python scripts/validate-complete-region-geography.py
python scripts/validate-settlement-insets.py
node scripts/validate-admin-explorer.cjs
node scripts/validate-admin-terrain-3d.cjs
node scripts/validate-settlement-ui.cjs
```

UI 验收需要 Playwright 和 Chromium；Playwright 不在默认模块搜索路径时，可通过 `PLAYWRIGHT_MODULE_PATH` 指定其模块路径。脚本自行启动本地静态服务器，桌面和手机截图写入 `.render-work/cultural-hierarchy-validation/`。

数据验收独立遍历当前 atlas 的实际区域，不依赖生成器声称的覆盖数量，检查全部可见入口、无环关系、反向父节点、三语内容、来源、区域资源引用、美国与墨西哥跳过族群层，以及藏地、蒙古语族、图瓦的重要分支。

完整地理验收把输出与完整源多边形及真实高程数据比较，包含墨西哥南部和尤卡坦、美国及俄罗斯离散地块等控制点，避免用已裁断的旧轮廓证明自身正确。建成区插图验收逐个检查独立坐标框：GHSL 建成区路径须裁剪到各自框内，已访城市标记也须使用所属插图的坐标变换，不能把主图或整页坐标混入插图。

行政浏览、交互式 3D 和建成区 UI 脚本分别验证双模型／图片与回退、真实网格及资源释放、图层开关及标记行为。仅调整文化文字或入口时不必重复未受影响的 3D 检查；修改投影、插图或叠加层时则必须运行对应的几何与 UI 验收。

浏览器验收从三张小图直接进入地域详情，检查经纬度命中、三语悬停、键盘和触屏操作，以及文化区到行政单元的前进与返回。

欧洲补充文化资料单独存放在 `scripts/atlas-europe-cultures.json`，由图生成器导入。每个条目保留实质文化介绍、三语文字、可追溯的官方或学术来源、上级社区、行政参照成员与范围说明。编辑者应直接维护这份资料，避免把省、州或国家的行政百科替换标题后当作文化介绍。

## 地域数据更新

在 `scripts/atlas_places.py` 维护共用地名。在 `scripts/atlas_regional_routes.py` 和 `scripts/atlas_european_regions.py` 维护地域成员与文化分区。琉球的奄美、宫古、八重山等岛群按完整岛屿轮廓分组。北韩的旅行标记是一层独立地理遮罩。

境外省级轮廓及来源记录在 `tools/relief-atlas/regions`。越南、老挝、北韩的基础数据来自 UN OCHA Common Operational Datasets。开城和罗先采用 OpenStreetMap 市界，并从原省级轮廓中扣除。省级城区中心使用归档的 GeoNames 坐标。每项来源和许可随数据保存。

```sh
python scripts/build-cultural-hierarchy.py
python scripts/build-complete-region-geography.py --hierarchy
python scripts/build-east-asian-admin.py
python scripts/build-cultural-hierarchy.py
python scripts/build-atlas-interactions.py
python scripts/build-atlas-landscape-photos.py
python scripts/build-settlement-overlays.py --regions-only --only hierarchy-
python scripts/build-settlement-overlays.py --only cod-
python scripts/build-edukai-subset.py
```

东亚及欧洲的新增小图命中区域使用与底图相同的坐标投影。地域详情单独拟合完整地理范围。行政单元和主城区各自使用高程数据，建成区数据来自 GHSL。
