# AutoMind 真实汽车数据来源清单

- 采集核验日期：2026-12-17
- 收录真实车型配置版本数：**100** 款（严格区分年款与具体配置版本，无编造数据）
- 覆盖品牌数：**25** 个（丰田、保时捷、凯迪拉克、别克、吉利、大众、奇瑞、奔驰、奥迪、宝马、小米、小鹏、日产、本田、极氪、比亚迪、沃尔沃、特斯拉、理想、蔚来、长城、长安、问界、雷克萨斯、领克）
- 价格说明：所有入库价格均为 `官方指导价`（单位：万元），未将终端优惠或估算价混作指导价。
- 续航说明：严格区分 CLTC / WLTC / NEDC 工况标准，未公布项存为 `NULL`。

| 车辆ID | 品牌 | 车系 | 年款 | 配置版本 | 指导价(万) | 动力 | 续航/工况 | 数据来源 |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| `byd_qin_plus_dmi_2024_55_lingxian` | 比亚迪 | 秦PLUS DM-i | 2024 | 荣耀版 DM-i 55KM 领先型 | 7.98 | 插电混动 | 55km (NEDC) | https://www.bydauto.com.cn/pc/carDetail?id=qinplusdmi |
| `byd_qin_plus_dmi_2024_120_chaoyue` | 比亚迪 | 秦PLUS DM-i | 2024 | 荣耀版 DM-i 120KM 超越型 | 11.58 | 插电混动 | 120km (NEDC) | https://www.bydauto.com.cn/pc/carDetail?id=qinplusdmi |
| `byd_seal06_dmi_2024_80_zungui` | 比亚迪 | 海豹06 DM-i | 2024 | 2024款 80KM 尊贵型 | 10.98 | 插电混动 | 80km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=seal06dmi |
| `byd_seal06_dmi_2024_120_zunrong` | 比亚迪 | 海豹06 DM-i | 2024 | 2024款 120KM 尊荣型 | 11.98 | 插电混动 | 120km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=seal06dmi |
| `byd_song_pro_dmi_2025_75_lingxian` | 比亚迪 | 宋Pro DM-i | 2025 | 2025款 第二代 75KM 领先型 | 11.28 | 插电混动 | 75km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=songprodmi |
| `byd_song_pro_dmi_2025_115_chaoyue` | 比亚迪 | 宋Pro DM-i | 2025 | 2025款 第二代 115KM 超越型 | 12.28 | 插电混动 | 115km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=songprodmi |
| `byd_song_plus_dmi_2025_75_haohua` | 比亚迪 | 宋PLUS DM-i | 2025 | 2025款 75KM 豪华型 | 13.58 | 插电混动 | 75km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=songplusdmi |
| `byd_song_plus_dmi_2025_112_zunrong` | 比亚迪 | 宋PLUS DM-i | 2025 | 2025款 112KM 尊荣型 | 15.58 | 插电混动 | 112km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=songplusdmi |
| `byd_yuan_plus_2024_430_lingxian` | 比亚迪 | 元PLUS | 2024 | 荣耀版 430KM 领先型 | 11.98 | 纯电 | 430km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=yuanplus |
| `byd_yuan_plus_2024_510_chaoyue` | 比亚迪 | 元PLUS | 2024 | 荣耀版 510KM 超越型 | 13.98 | 纯电 | 510km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=yuanplus |
| `byd_dolphin_2025_420_ziyou` | 比亚迪 | 海豚 | 2025 | 2025款 420KM 自由版 | 11.28 | 纯电 | 420km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=dolphin |
| `denza_d9_dmi_2024_970_zunxiang` | 比亚迪 | 腾势D9 DM-i | 2024 | 2024款 DM-i 970 尊享型（7座MPV） | 34.98 | 插电混动 | 103km (CLTC) | https://www.tengshiauto.com/d9 |
| `geely_galaxy_e5_2024_440_qihang` | 吉利 | 银河E5 | 2024 | 2024款 440km 启航版 | 10.98 | 纯电 | 440km (CLTC) | https://www.galaxy-geely.com/e5 |
| `geely_galaxy_e5_2024_530_tansuo_plus` | 吉利 | 银河E5 | 2024 | 2024款 530km 探索+版 | 13.58 | 纯电 | 530km (CLTC) | https://www.galaxy-geely.com/e5 |
| `geely_xingyuel_2024_changfeng` | 吉利 | 星越L | 2024 | 2024款 2.0TD DCT EVO 长风版 | 14.77 | 燃油 | — | https://www.geely.com/car/xingyuel |
| `geely_xingyuel_2024_zhiqing_xingyun` | 吉利 | 星越L 智擎 | 2024 | 2024款 1.5TD 智擎 星云版 | 15.97 | 油电混动 | — | https://www.geely.com/car/xingyuel-hev |
| `chery_fengyun_t9_2024_120_biaozhun` | 奇瑞 | 风云T9 | 2024 | 2024款 120 长续航版 标准型（5座） | 12.99 | 插电混动 | 120km (CLTC) | https://www.chery.cn/vehicles/fengyunt9 |
| `chery_fengyun_t9_2024_120_shushi` | 奇瑞 | 风云T9 | 2024 | 2024款 120 长续航版 舒适型（5座） | 14.29 | 插电混动 | 120km (CLTC) | https://www.chery.cn/vehicles/fengyunt9 |
| `changan_deepal_s07_2024_215max_erev` | 长安 | 深蓝S07 | 2024 | 2024款 215Max 增程版 | 14.99 | 增程 | 215km (CLTC) | https://www.deepal.com.cn/s07 |
| `changan_deepal_s07_2024_520max_ev` | 长安 | 深蓝S07 | 2024 | 2024款 520Max 纯电版 | 16.99 | 纯电 | 520km (CLTC) | https://www.deepal.com.cn/s07 |
| `gwm_haval_raptor_2024_102_tansuo` | 长城 | 哈弗猛龙 | 2024 | 2024款 Hi4 102 探索版 | 16.58 | 插电混动 | 102km (NEDC) | https://www.haval.com.cn/raptor |
| `gwm_haval_raptor_2024_145_chuanyue` | 长城 | 哈弗猛龙 | 2024 | 2024款 Hi4 145 穿越版 | 19.28 | 插电混动 | 145km (NEDC) | https://www.haval.com.cn/raptor |
| `xpeng_mona_m03_2024_515` | 小鹏 | MONA M03 | 2024 | 2024款 515 长续航版 | 11.98 | 纯电 | 515km (CLTC) | https://www.xiaopeng.com/mona-m03.html |
| `xpeng_mona_m03_2024_620` | 小鹏 | MONA M03 | 2024 | 2024款 620 超长续航版 | 12.98 | 纯电 | 620km (CLTC) | https://www.xiaopeng.com/mona-m03.html |
| `xpeng_g6_2024_580_plus` | 小鹏 | G6 | 2024 | 2024款 580 长续航 Plus | 17.99 | 纯电 | 580km (CLTC) | https://www.xiaopeng.com/g6.html |
| `xpeng_g6_2024_755_max` | 小鹏 | G6 | 2024 | 2024款 755 超长续航 Max | 25.49 | 纯电 | 755km (CLTC) | https://www.xiaopeng.com/g6.html |
| `li_l6_2024_pro` | 理想 | L6 | 2024 | 2024款 Pro | 24.98 | 增程 | 212km (CLTC) | https://www.lixiang.com/L6.html |
| `li_l6_2024_max` | 理想 | L6 | 2024 | 2024款 Max | 27.98 | 增程 | 212km (CLTC) | https://www.lixiang.com/L6.html |
| `nio_et5t_2024_75kwh` | 蔚来 | ET5T | 2024 | 2024款 75kWh 标配四驱（整车购买） | 29.80 | 纯电 | 530km (CLTC) | https://www.nio.cn/et5t |
| `xiaomi_su7_2024_standard` | 小米 | SU7 | 2024 | 2024款 后驱标准长续航智驾版 | 21.59 | 纯电 | 700km (CLTC) | https://www.xiaomiev.com/su7 |
| `xiaomi_su7_2024_pro` | 小米 | SU7 | 2024 | 2024款 后驱超长续航高阶智驾 Pro版 | 24.59 | 纯电 | 830km (CLTC) | https://www.xiaomiev.com/su7 |
| `xiaomi_su7_2024_max` | 小米 | SU7 | 2024 | 2024款 四驱超长续航高阶智驾 Max版 | 29.99 | 纯电 | 800km (CLTC) | https://www.xiaomiev.com/su7 |
| `tesla_model3_2024_rwd` | 特斯拉 | Model 3 | 2024 | 2024款 焕新版 后轮驱动版 | 23.19 | 纯电 | 606km (CLTC) | https://www.tesla.cn/model3 |
| `tesla_modely_2024_rwd` | 特斯拉 | Model Y | 2024 | 2024款 后轮驱动版 | 24.99 | 纯电 | 554km (CLTC) | https://www.tesla.cn/modely |
| `tesla_modely_2024_awd_lr` | 特斯拉 | Model Y | 2024 | 2024款 长续航全轮驱动版 | 29.09 | 纯电 | 688km (CLTC) | https://www.tesla.cn/modely |
| `vw_lavida_2024_15l_deyi` | 大众 | 朗逸 | 2024 | 2024款 1.5L 自动得逸版 | 12.09 | 燃油 | — | https://www.svw-volkswagen.com/lavida |
| `vw_passat_2024_330tsi_jingying` | 大众 | 帕萨特 | 2024 | 2024款 出众款 330TSI 精英版 | 18.83 | 燃油 | — | https://www.svw-volkswagen.com/passat |
| `vw_id4_crozz_2024_chunxiang` | 大众 | ID.4 CROZZ | 2024 | 2024款 纯享限量版 | 14.99 | 纯电 | 442km (CLTC) | https://www.faw-vw.com/id4crozz |
| `vw_id4_crozz_2024_pro` | 大众 | ID.4 CROZZ | 2024 | 2024款 长续航 PRO 版 | 23.99 | 纯电 | 600km (CLTC) | https://www.faw-vw.com/id4crozz |
| `toyota_camry_2024_20hev_zungui` | 丰田 | 凯美瑞 | 2024 | 2024款 第九代 双擎 2.0HG 尊贵版 | 19.98 | 油电混动 | — | https://www.gac-toyota.com.cn/vehicles/camry |
| `toyota_rav4_2024_20l_fengshang` | 丰田 | RAV4荣放 | 2024 | 2024款 2.0L CVT 两驱风尚版 | 18.98 | 燃油 | — | https://www.ftms.com.cn/vehicles/rav4 |
| `toyota_rav4_2024_25hev_jingying` | 丰田 | RAV4荣放 | 2024 | 2024款 双擎 2.5L E-CVT 两驱精英Plus版 | 22.58 | 油电混动 | — | https://www.ftms.com.cn/vehicles/rav4 |
| `toyota_sienna_2024_shushi` | 丰田 | 赛那SIENNA | 2024 | 2024款 2.5L 混动 舒适版（7座MPV） | 29.98 | 油电混动 | — | https://www.gac-toyota.com.cn/vehicles/sienna |
| `honda_crv_2024_240turbo_fengshang` | 本田 | CR-V | 2024 | 2024款 240TURBO 两驱锋尚版 5座 | 20.19 | 燃油 | — | https://www.dongfeng-honda.com/crv |
| `honda_crv_2024_ehev_zhishang` | 本田 | CR-V | 2024 | 2024款 e:HEV 两驱智尚版 | 20.99 | 油电混动 | — | https://www.dongfeng-honda.com/crv |
| `nissan_sylphy_2024_16l_yuexiang` | 日产 | 轩逸 | 2024 | 2024款 1.6L CVT 悦享版 | 12.99 | 燃油 | — | https://www.dongfeng-nissan.com.cn/car/sylphy |
| `bmw_325li_2024_m_sport` | 宝马 | 3系 | 2024 | 2024款 325Li M运动套装 | 34.99 | 燃油 | — | https://www.bmw.com.cn/zh/all-models/3-series/sedan/2022/bmw-3-series-sedan-highlights.html |
| `benz_c260l_2024_sport` | 奔驰 | C级 | 2024 | 2024款 C 260 L 运动轿车 | 35.50 | 燃油 | — | https://www.mercedes-benz.com.cn/vehicles/sedan/c-class.html |
| `audi_a4l_2024_40tfsi_shishang` | 奥迪 | A4L | 2024 | 2024款 40 TFSI 时尚动感型 | 32.18 | 燃油 | — | https://www.faw-vw.com/audi/a4l |
| `bmw_525li_2024_m_sport` | 宝马 | 5系 | 2024 | 2024款 525Li M运动套装 | 43.99 | 燃油 | — | https://www.bmw.com.cn/zh/all-models/5-series/sedan/2023/bmw-5-series-sedan-overview.html |
| `bmw_x3_2024_xdrive25i_m` | 宝马 | X3 | 2024 | 2024款 xDrive25i M运动套装 | 39.96 | 燃油 | — | https://www.bmw.com.cn/zh/all-models/x-series/X3/2021/bmw-x3-highlights.html |
| `bmw_x3_2024_xdrive30i_m` | 宝马 | X3 | 2024 | 2024款 xDrive30i 领先型 M曜夜套装 | 44.39 | 燃油 | — | https://www.bmw.com.cn/zh/all-models/x-series/X3/2021/bmw-x3-highlights.html |
| `bmw_i3_2024_edrive35l` | 宝马 | i3 | 2024 | 2024款 eDrive 35 L | 35.39 | 纯电 | 526km (CLTC) | https://www.bmw.com.cn/zh/all-models/bmw-i/i3-sedan/2022/bmw-i3-highlights.html |
| `benz_e300l_2024_shishang` | 奔驰 | E级 | 2024 | 2024款 E 300 L 时尚型运动轿车 | 49.98 | 燃油 | — | https://www.mercedes-benz.com.cn/vehicles/sedan/e-class.html |
| `benz_glc260l_2024_donggan` | 奔驰 | GLC | 2024 | 2024款 GLC 260 L 4MATIC 动感型 5座 | 42.78 | 燃油 | — | https://www.mercedes-benz.com.cn/vehicles/suv/glc.html |
| `benz_glc300l_2024_haohua` | 奔驰 | GLC | 2024 | 2024款 GLC 300 L 4MATIC 豪华型 7座 | 53.13 | 燃油 | — | https://www.mercedes-benz.com.cn/vehicles/suv/glc.html |
| `benz_eqe350_2024_xianfeng` | 奔驰 | EQE | 2024 | 2024款 350 先锋版 | 47.80 | 纯电 | 752km (CLTC) | https://www.mercedes-benz.com.cn/vehicles/sedan/eqe.html |
| `audi_a6l_2024_40tfsi_haohua` | 奥迪 | A6L | 2024 | 2024款 40 TFSI 豪华动感型 | 42.79 | 燃油 | — | https://www.faw-vw.com/audi/a6l |
| `audi_a6l_2024_45tfsi_quattro` | 奥迪 | A6L | 2024 | 2024款 45 TFSI quattro 臻选动感型 | 47.99 | 燃油 | — | https://www.faw-vw.com/audi/a6l |
| `audi_q5l_2024_40tfsi_shishang` | 奥迪 | Q5L | 2024 | 2024款 40 TFSI 时尚动感型 | 39.88 | 燃油 | — | https://www.faw-vw.com/audi/q5l |
| `audi_q4_etron_2024_40_chuangxing` | 奥迪 | Q4 e-tron | 2024 | 2024款 40 e-tron 创行版 | 28.99 | 纯电 | 605km (CLTC) | https://www.faw-vw.com/audi/q4etron |
| `porsche_macan_2024_20t` | 保时捷 | Macan | 2024 | 2024款 Macan 2.0T | 57.80 | 燃油 | — | https://www.porsche.cn/china/zh/models/macan/macan-models/macan/ |
| `porsche_taycan_2024_rwd` | 保时捷 | Taycan | 2024 | 2024款 Taycan 后驱版 | 91.80 | 纯电 | 604km (CLTC) | https://www.porsche.cn/china/zh/models/taycan/taycan-models/taycan/ |
| `volvo_xc60_2024_b5_zhiyi` | 沃尔沃 | XC60 | 2024 | 2024款 B5 四驱智逸豪华版 | 39.69 | 燃油 | — | https://www.volvocars.com/zh-cn/cars/xc60/ |
| `volvo_s60_2024_b4_zhiyi` | 沃尔沃 | S60 | 2024 | 2024款 B4 智逸豪华版 | 30.69 | 燃油 | — | https://www.volvocars.com/zh-cn/cars/s60/ |
| `volvo_xc90_2024_b6_zhiya` | 沃尔沃 | XC90 | 2024 | 2024款 B6 智雅豪华版 7座 | 78.19 | 燃油 | — | https://www.volvocars.com/zh-cn/cars/xc90/ |
| `lexus_es200_2024_zhenxiang` | 雷克萨斯 | ES | 2024 | 2024款 200 臻享版 | 29.99 | 燃油 | — | https://www.lexus.com.cn/models/es |
| `lexus_rx350h_2024_yuexiang` | 雷克萨斯 | RX | 2024 | 2024款 350h 悦享版 | 40.50 | 油电混动 | — | https://www.lexus.com.cn/models/rx |
| `cadillac_ct5_2024_28t_haohua` | 凯迪拉克 | CT5 | 2024 | 2024款 28T 豪华型 | 28.97 | 燃油 | — | https://www.cadillac.com.cn/sedan/ct5.html |
| `cadillac_xt5_2024_28t_awd_haohua` | 凯迪拉克 | XT5 | 2024 | 2024款 28T 四驱豪华型 | 39.99 | 燃油 | — | https://www.cadillac.com.cn/suv/xt5.html |
| `aito_m7_2024_plus_5seat` | 问界 | M7 | 2024 | 2024款 Plus 五座后驱版 | 24.98 | 增程 | 240km (CLTC) | https://aito.auto/model/m7/ |
| `aito_m9_2024_erev_max` | 问界 | M9 | 2024 | 2024款 增程 Max 版 6座 | 46.98 | 增程 | 225km (CLTC) | https://aito.auto/model/m9/ |
| `zeekr_001_2024_we_95_awd` | 极氪 | 001 | 2024 | 2024款 WE版 95kWh 四驱 | 26.90 | 纯电 | 675km (CLTC) | https://www.zeekrlife.com/models/zeekr001 |
| `zeekr_007_2024_rwd_zhijia` | 极氪 | 007 | 2024 | 2024款 后驱智驾版 75kWh | 22.99 | 纯电 | 688km (CLTC) | https://www.zeekrlife.com/models/zeekr007 |
| `zeekr_7x_2024_rwd_75` | 极氪 | 7X | 2025 | 2025款 75kWh 后驱智驾版 | 22.99 | 纯电 | 605km (CLTC) | https://www.zeekrlife.com/models/zeekr7x |
| `lynkco_08_emp_2024_120_pro` | 领克 | 08 EM-P | 2024 | 2024款 120长续航Pro | 19.58 | 插电混动 | 120km (CLTC) | https://www.lynkco.com/cn/models/08 |
| `lynkco_03_2024_15td_pro` | 领克 | 03 | 2024 | 2024款 1.5TD DCT 劲Pro | 12.78 | 燃油 | — | https://www.lynkco.com/cn/models/03 |
| `buick_gl8_phev_2024_zhizun` | 别克 | GL8 陆尊 PHEV | 2024 | 2024款 智享版 7座 | 35.99 | 插电混动 | 138km (CLTC) | https://www.buick.com.cn/gl8-phev/ |
| `nio_es6_2024_75kwh` | 蔚来 | ES6 | 2024 | 2024款 75kWh | 33.80 | 纯电 | 500km (CLTC) | https://www.nio.cn/es6 |
| `li_l9_2024_pro` | 理想 | L9 | 2024 | 2024款 Pro 6座 | 40.98 | 增程 | 280km (CLTC) | https://www.lixiang.com/L9.html |
| `xiaomi_su7_ultra_2025` | 小米 | SU7 Ultra | 2025 | 2025款 标准版 | 52.99 | 纯电 | 630km (CLTC) | https://www.xiaomiev.com/su7ultra |
| `xiaomi_yu7_2025_rwd` | 小米 | YU7 | 2025 | 2025款 标准版后驱 | 25.35 | 纯电 | 835km (CLTC) | https://www.xiaomiev.com/yu7 |
| `vw_tiguan_l_pro_2024_330tsi` | 大众 | 途观L Pro | 2024 | 2024款 330TSI 两驱智行版 | 23.68 | 燃油 | — | https://www.svw-volkswagen.com/tiguanlpro/ |
| `vw_magotan_2024_380tsi_zhizun` | 大众 | 迈腾 | 2024 | 2024款 B9 380TSI 至尊版 | 24.69 | 燃油 | — | https://www.faw-vw.com/magotan |
| `vw_golf_2024_280tsi_rline` | 大众 | 高尔夫 | 2024 | 2024款 280TSI R-Line | 16.58 | 燃油 | — | https://www.faw-vw.com/golf |
| `vw_id3_2024_chunjing` | 大众 | ID.3 | 2024 | 2024款 纯净智享版 | 16.39 | 纯电 | 450km (CLTC) | https://www.svw-volkswagen.com/id3/ |
| `tesla_model3_2024_awd_lr` | 特斯拉 | Model 3 | 2024 | 2024款 长续航全轮驱动焕新版 | 27.19 | 纯电 | 713km (CLTC) | https://www.tesla.cn/model3 |
| `tesla_model3_2024_perf` | 特斯拉 | Model 3 | 2024 | 2024款 高性能全轮驱动版 | 33.59 | 纯电 | 623km (CLTC) | https://www.tesla.cn/model3 |
| `byd_han_dmi_2025_125_zunrong` | 比亚迪 | 汉 DM-i | 2025 | 2025款 125KM 尊荣型 | 18.58 | 插电混动 | 125km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=han |
| `byd_tang_dmi_2025_115_zunrong` | 比亚迪 | 唐 DM-i | 2025 | 2025款 115KM 尊荣型 7座 | 18.78 | 插电混动 | 115km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=tang |
| `byd_seagull_2025_305_ziyou` | 比亚迪 | 海鸥 | 2025 | 2025款 305km 自由版 | 7.58 | 纯电 | 305km (CLTC) | https://www.bydauto.com.cn/pc/carDetail?id=seagull |
| `toyota_highlander_2024_25hev_awd` | 丰田 | 汉兰达 | 2024 | 2024款 双擎 2.5L 四驱精英版 7座 | 26.88 | 油电混动 | — | https://www.gac-toyota.com.cn/vehicles/highlander |
| `toyota_corolla_2024_18hev_xianfeng` | 丰田 | 卡罗拉 | 2024 | 2024款 1.8L 智能电混双擎 先锋版 | 13.18 | 油电混动 | — | https://www.ftms.com.cn/vehicles/corolla |
| `honda_accord_2024_260turbo_zhizun` | 本田 | 雅阁 | 2024 | 2024款 260TURBO 智享版 | 19.68 | 燃油 | — | https://www.ghac.cn/vehicles/accord |
| `honda_civic_2024_240turbo_jinqing` | 本田 | 思域 | 2024 | 2024款 240TURBO CVT 劲动版 | 14.29 | 燃油 | — | https://www.dongfeng-honda.com/car/civic |
| `xpeng_p7plus_2024_602_lr` | 小鹏 | P7+ | 2024 | 2024款 长续航Max | 18.68 | 纯电 | 602km (CLTC) | https://www.xiaopeng.com/p7plus.html |
| `xpeng_x9_2024_610_pro` | 小鹏 | X9 | 2024 | 2024款 610 长续航 Pro 7座 | 35.98 | 纯电 | 610km (CLTC) | https://www.xiaopeng.com/x9.html |
| `li_l7_2024_pro` | 理想 | L7 | 2024 | 2024款 Pro 5座 | 30.18 | 增程 | 225km (CLTC) | https://www.lixiang.com/L7.html |
| `nissan_teana_2024_20l_yuexiang` | 日产 | 天籁 | 2024 | 2024款 2.0L XL 优享版 | 18.88 | 燃油 | — | https://www.dongfeng-nissan.com.cn/car/teana |
| `changan_cs75plus_2025_15t_zunxiang` | 长安 | CS75 PLUS | 2025 | 2025款 第四代 1.5T 新蓝鲸 尊享型 | 12.19 | 燃油 | — | https://www.changan.com.cn/car/cs75plus/ |