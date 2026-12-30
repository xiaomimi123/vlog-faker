"""Platform-specific publishing copy (抖音 / 小红书 / 微信视频号) with rule validation & persistence."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PUBLISH_COPY_STORE_REL = Path("output/.deliverables_publish_copy.json")

PLATFORM_ORDER: Tuple[str, ...] = ("douyin", "xiaohongshu", "shipinhao")

PLATFORM_RULES: Dict[str, Dict[str, Any]] = {
    "douyin": {
        "id": "douyin",
        "name": "抖音",
        "short_name": "抖音",
        "title_label": "视频标题 / 首行钩子",
        "title_max": 30,
        "title_ideal": "15–25字（前15字黄金留存）",
        "desc_label": "视频简介（发布描述）",
        "desc_max": 300,
        "desc_fold": 55,
        "desc_hint": "建议 50–120 字直给看点，结尾留问题促评论",
        "tag_min": 2,
        "tag_max": 4,
        "tag_format": "#tag",
        "forbid_comma": False,
        "forbid_hash": False,
        "rules_summary": "标题建议≤30字 · 简介50–120字直给钩子 · 推荐 2–4 个精准 #话题 · 禁用极限词",
    },
    "xiaohongshu": {
        "id": "xiaohongshu",
        "name": "小红书",
        "short_name": "小红书",
        "title_label": "笔记标题（硬限20字）",
        "title_max": 20,
        "title_ideal": "≤20字（前12字核心看点）",
        "desc_label": "笔记正文（短句分段）",
        "desc_max": 1000,
        "desc_fold": 120,
        "desc_hint": "多空行分段 + 干货总结 + 首尾自然埋搜索关键词",
        "tag_min": 3,
        "tag_max": 5,
        "tag_format": "#tag",
        "forbid_comma": False,
        "forbid_hash": False,
        "rules_summary": "标题硬限≤20字 · 正文短句空行分段埋关键词 · 推荐 3–5 个 #话题 · 禁极限词与导流",
    },
    "shipinhao": {
        "id": "shipinhao",
        "name": "微信视频号",
        "short_name": "视频号",
        "title_label": "短标题（硬限16字·禁逗号/#）",
        "title_max": 16,
        "title_ideal": "6–16字（严禁逗号与#号）",
        "desc_label": "视频描述（前55字防折叠）",
        "desc_max": 1000,
        "desc_fold": 55,
        "desc_hint": "超过3行(约55字)自动折叠，核心看点放前两行，适合真诚分享口吻",
        "tag_min": 1,
        "tag_max": 3,
        "tag_format": "#tag#",
        "forbid_comma": True,
        "forbid_hash": True,
        "rules_summary": "短标题≤16字且严禁逗号与#号 · 描述前55字防折叠 · 推荐 1–3 个 #话题# · 禁站外导流",
    },
}

FORBIDDEN_TERMS: Tuple[str, ...] = (
    "第一名",
    "全国第一",
    "全网第一",
    "最佳",
    "最高级",
    "国家级",
    "绝对",
    "全网唯一",
    "稳赚",
    "根治",
    "加微信",
    "加V",
    "V我",
    "私信进群",
    "私信拉群",
    "留手机号",
)


def _norm_tag(raw: Any) -> str:
    s = str(raw or "").strip()
    s = s.strip("#＃ \t\r\n")
    s = re.sub(r"\s+", "", s)
    return s


def _norm_tags(raw: Any) -> List[str]:
    if isinstance(raw, str):
        parts = re.split(r"[,\s，、#＃;；]+", raw)
    elif isinstance(raw, list):
        parts = list(raw)
    else:
        parts = []
    out: List[str] = []
    seen = set()
    for p in parts:
        t = _norm_tag(p)
        if t and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def format_tags(platform: str, tags: List[str]) -> str:
    fmt = PLATFORM_RULES.get(platform, {}).get("tag_format", "#tag")
    clean = _norm_tags(tags)
    if fmt == "#tag#":
        return " ".join(f"#{t}#" for t in clean)
    return " ".join(f"#{t}" for t in clean)


def validate_platform_copy(platform: str, data: Dict[str, Any]) -> Dict[str, Any]:
    rule = PLATFORM_RULES[platform]
    title = str(data.get("title") or "").strip()
    desc = str(data.get("desc") or "").strip()
    tags = _norm_tags(data.get("tags") or [])

    issues: List[Dict[str, str]] = []
    t_len = len(title)
    d_len = len(desc)
    tag_cnt = len(tags)

    if t_len == 0:
        issues.append({"level": "error", "msg": "标题不能为空"})
    elif t_len > rule["title_max"]:
        issues.append({"level": "error", "msg": f"标题超长：当前 {t_len} 字，上限 {rule['title_max']} 字"})

    if rule.get("forbid_comma") and ("," in title or "，" in title):
        issues.append({"level": "error", "msg": "视频号短标题严禁包含逗号（可改用空格或竖线）"})
    if rule.get("forbid_hash") and ("#" in title or "＃" in title):
        issues.append({"level": "error", "msg": "视频号短标题严禁包含 # 号"})

    if d_len > rule["desc_max"]:
        issues.append({"level": "error", "msg": f"简介/描述超长：当前 {d_len} 字，上限 {rule['desc_max']} 字"})
    elif d_len == 0:
        issues.append({"level": "warn", "msg": "建议补充简介/描述文案，有利于搜索与推荐"})

    if tag_cnt < rule["tag_min"] or tag_cnt > rule["tag_max"]:
        issues.append({
            "level": "warn",
            "msg": f"话题建议 {rule['tag_min']}–{rule['tag_max']} 个，当前 {tag_cnt} 个",
        })

    combined = f"{title}\n{desc}\n{' '.join(tags)}"
    hit_terms = [term for term in FORBIDDEN_TERMS if term in combined]
    if hit_terms:
        issues.append({
            "level": "warn",
            "msg": f"检测到疑似违禁/导流词：{'、'.join(hit_terms)}",
        })

    has_error = any(x["level"] == "error" for x in issues)
    has_warn = any(x["level"] == "warn" for x in issues)
    status = "error" if has_error else ("warn" if has_warn else "ok")
    return {
        "status": status,
        "title_len": t_len,
        "desc_len": d_len,
        "tag_count": tag_cnt,
        "issues": issues,
    }


CURATED_PUBLISH_PACKS: Dict[str, Dict[str, Dict[str, Any]]] = {
    "2026-12-29_coffee_koubo": {
        "douyin": {
            "title": "销量TOP3咖啡豆盲评！5月老批次小蓝瓶竟18.5分夺冠",
            "desc": "自费买齐淘宝销量前三的3款网红咖啡豆（蓝瓶张园限定、%Arabica京都拿铁、乔治队长NO.15瑰夏），统一12g粉95°C水全员盲评！现场磨豆机罢工、宇冰0.5分引发算术CPU烧干，最后18.5分夺冠的小蓝瓶一翻袋背竟是5月老豆？单杯真实成本¥4.05到¥8.34全算清，这3款你更想试哪杯？",
            "tags": ["咖啡豆测评", "咖啡盲测", "蓝瓶咖啡", "办公室日常"],
        },
        "xiaohongshu": {
            "title": "销量TOP3咖啡豆盲评！5月老豆竟夺冠",
            "desc": "自费买齐淘宝销量前三的网红咖啡豆，办公室全员盲评打分，结果居然大反转！\n\n真实参数与盲评成绩单（12g/杯实算）：\n- #1 蓝瓶 张园店限定（18.5分）：中深烘拼配，黑巧麦芽糖蓝莓调，均价¥113.5/袋（¥6.81/杯）⚠实查2026/05/27产，已过60天赏味期仍凭均衡适口拿高分\n- #2 %Arabica 京都拿铁（11.5分）：中深烘拼配，焦苦浓醇，实付¥139/袋（¥8.34/杯），12/16产\n- #3 乔治队长 NO.15班其玛吉瑰夏（8.0分）：实为浅烘单一产地瑰夏SOE（非拼配），12/25现烘最新鲜，券后¥67.5/袋（¥4.05/杯），先浓后淡喝法有点吃亏但性价比超高\n\n全程笑点密集：磨豆机罢工、0.5分算术烧脑、“是不是刷锅水”名场面拉满～这3款你平时回购哪一款？",
            "tags": ["咖啡豆测评", "咖啡盲测", "蓝瓶咖啡", "手冲咖啡", "性价比咖啡"],
        },
        "shipinhao": {
            "title": "销量前三咖啡豆盲评5月老豆逆袭",
            "desc": "自费买齐淘宝销量前三的蓝瓶、%Arabica和乔治队长瑰夏，在办公室统一冲煮盲评打分。结果18.5分夺冠的蓝瓶一查竟是5月老批次，实付单杯成本从4块05到8块34全算清楚，帮你选豆不踩坑。",
            "tags": ["咖啡豆测评", "咖啡盲测", "手冲咖啡"],
        },
    },
    "2026-12-26_coffee_koubo:comedy": {
        "douyin": {
            "title": "8人闭卷考云南4种咖啡豆！喝出张裕解百纳冠军喜提2颗巧克力",
            "desc": "上期开卷品完云南4种处理法，这期老板娘直接升级8人闭卷大考！结果闻香瓶先当场乱套、全员狂玩早间排毒巧克力梗，灰卫衣小哥张口就是“长城干白/张裕解百纳/红烧清蒸”喜提0分，最后8个人只有张怡一人全对，奖励竟是两颗排毒巧克力？你能盲喝猜对几杯？",
            "tags": ["咖啡盲测", "办公室搞笑", "职场日常", "云南咖啡"],
        },
        "xiaohongshu": {
            "title": "8人闭卷盲测咖啡！喝出解百纳笑疯了",
            "desc": "上期开卷记笔记，这期老板娘突袭开启8人闭卷盲测大考！\n\n全场名场面合集：\n- 开场闻香瓶互相传递直接拿乱，全员甩锅\n- 狂回扣早间排毒巧克力梗：“放心今天咖啡豆非常安全”\n- 灰卫衣小哥封神：“红酒味是长城干白/张裕解百纳”，忘掉蜜处理狂喊“红烧！清蒸！”\n- 临时改规则防抄作业，还上演张玲/冰怡名字大乱炖\n- 最终8人仅张怡4/4全对，喜提两颗巧克力奖励～\n\n这期笑到腹肌疼，换成你上场能拿几分？",
            "tags": ["咖啡盲测", "办公室日常", "职场搞笑", "云南咖啡", "搞笑日常"],
        },
        "shipinhao": {
            "title": "8人闭卷考云南4种咖啡豆大翻车",
            "desc": "上期开卷这期直接闭卷大考，8位小伙伴盲喝云南4种处理法咖啡豆，现场笑料不断，有人喝出张裕解百纳和红烧清蒸，最终只有1人全对。换成你能猜中几杯？",
            "tags": ["咖啡盲测", "办公室日常", "搞笑日常"],
        },
    },
    "2026-12-26_coffee_koubo:pro": {
        "douyin": {
            "title": "云南4种处理法双盲实测！8人正确率从8/8骤降到1/8",
            "desc": "同一云南产区、同为浅中烘焙的4种咖啡处理法（水洗桂花/厌氧日晒/红酒日晒/红蜜），采用出题人都不知道杯序的严格双盲实测！统一12g/95°C/350ml/4分钟浸泡，8位样本实测结果揭晓：8/8 → 6/8 → 1/8 → 1/8，为什么降温后红酒日晒和红蜜如此容易混淆？",
            "tags": ["咖啡盲测", "云南咖啡", "咖啡豆处理法", "手冲咖啡"],
        },
        "xiaohongshu": {
            "title": "云南4种处理法双盲实测！数据超真实",
            "desc": "控制产地与烘焙度一致，只测试处理法差异——用气囊闻香瓶+严格双盲杯测记录8位样本真实辨识率。\n\n官方包装实名与正确率汇总：\n- 云南桂花（水洗·桂花风味）：8/8（100%）花香辨识度极高\n- 厌氧日晒-云南（普洱）：6/8（75%）发酵酒香很明确\n- 红酒日晒（云南普洱）：1/8（12.5%）放凉后酸感飙升压住酒香\n- 红蜜-云南（孟连）：1/8（12.5%）甜酸柔和易与日晒重叠\n\n核心发现：降温酸感上升 + 排在重发酵厌氧之后产生味觉疲劳，是后两杯大规模猜反的关键原因。欢迎评论区交流你的杯测经验～",
            "tags": ["咖啡测评", "云南咖啡", "手冲咖啡", "咖啡豆处理法", "咖啡干货"],
        },
        "shipinhao": {
            "title": "云南4种咖啡处理法双盲实测解析",
            "desc": "同源云南浅中烘4种处理法开展严格双盲实测，统一12g粉95度水浸泡4分钟。8人实测正确率从8/8降至1/8，拆解降温酸感变化与味觉疲劳背后的原因。",
            "tags": ["云南咖啡", "咖啡盲测", "咖啡知识"],
        },
    },
    "2026-12-26_vlog": {
        "douyin": {
            "title": "给全公司分了排毒巧克力没说清！全员连夜拉脱水了？",
            "desc": "周六一早被公司群消息笑醒！昨天随手给小伙伴分的益生菌排毒巧克力没说清用量，有人连吃4颗通宵没睡、有人以为丸子没煮熟、还有人打麻将打一半喊暂停！紧急赶去公司慰问，再点几箱山姆椰子水赔罪补电解质～你们公司也有这么欢乐的乌龙吗？",
            "tags": ["职场日常", "办公室搞笑", "日常Vlog", "搞笑乌龙"],
        },
        "xiaohongshu": {
            "title": "分排毒巧克力没说清！全员连夜拉脱水？",
            "desc": "周六一早被公司群消息直接从床上笑醒！\n\n昨天把朋友寄的益生菌排毒巧克力分给小伙伴，结果没说清一次只能吃一颗，全员当普通零食炫完了：\n- 有人连炫4颗一晚上没睡\n- 有人开车到地库憋不住直接冲回家\n- 有人打麻将打到一半疯狂喊暂停\n- 还有人默默以为是聚餐丸子没煮熟\n\n吓得我赶紧冲去公司慰问案发现场，顺手下单几箱山姆100%椰子水给大家补电解质赔罪～\n（声明一下是正规益生菌排毒巧克力，排完就没事啦！）",
            "tags": ["办公室日常", "职场搞笑", "日常Vlog", "打工人的快乐", "生活碎片"],
        },
        "shipinhao": {
            "title": "分排毒巧克力闹出全公司大乌龙",
            "desc": "周六一早收到小伙伴消息笑到停不下来，昨天分的益生菌排毒巧克力没说清用量，有人连吃4颗、有人打麻将喊暂停，赶紧买几箱山姆椰子水去公司给大家补电解质赔罪。",
            "tags": ["日常Vlog", "职场日常", "搞笑日常"],
        },
    },
    "2026-12-24_coffee_koubo": {
        "douyin": {
            "title": "同一产区云南豆4种处理法！老板娘用AI恶补盲投5:2:1:0",
            "desc": "同样的云南产区，日晒、水洗、蜜处理、厌氧日晒差多大？老板娘开场自曝全忘光，现场开手机找AI恶补！最后3-2-1同时手戳盲投，桂花香豆子断层拿5票，红酒日晒竟然0票？你喝咖啡更爱干净花果香还是重发酵酒香？评论区聊聊～",
            "tags": ["咖啡测评", "云南咖啡", "咖啡豆处理法", "办公室日常"],
        },
        "xiaohongshu": {
            "title": "云南豆4种处理法横评！盲投5:2:1:0",
            "desc": "同一产区的云南咖啡豆，换了处理法风味差这么大！\n\n这期办公室横评4款浅中烘云南豆：\n1. 厌氧日晒：发酵酒香超级明显，一闻就认出来\n2. 红蜜处理：甜橙茶花调，入口顺滑柔和\n3. 云南桂花（水洗）：桂花柑橘香超突出，全员盲投5票拿下人气王\n4. 红酒日晒：带微醺浆果与巧克力韵味，结果居然0票\n\n开场老板娘紧急查AI恶补知识点，中间还闹了护手霜串味乌龙，笑料和干货都拉满～\n你平时手冲更偏爱哪种处理法？",
            "tags": ["咖啡测评", "云南咖啡", "手冲咖啡", "咖啡豆处理法", "办公室Vlog"],
        },
        "shipinhao": {
            "title": "云南豆4种处理法办公室盲投结果",
            "desc": "同样是云南豆，4种处理法喝起来差异竟这么大！老板娘开场临时补课，最后全员3-2-1手戳盲投投出5:2:1:0。云南桂花香超受欢迎，厌氧发酵香一闻就知。你更喜欢哪一款风味？",
            "tags": ["云南咖啡", "咖啡盲测", "手冲咖啡"],
        },
    },
    "2026-12-23_vlog": {
        "douyin": {
            "title": "13℃周末带娃跳母女爵士舞！跳完烤肉却闹了个大乌龙",
            "desc": "周末带女儿解锁人生第一次母女爵士舞，跳完课女儿还反向夸我“我可以教你哦”，心都化了！运动完兴冲冲吃烤肉，结果真实记录：这顿菜不太新鲜下次不去了。出门女儿躺按摩椅以为能玩游戏，差点闹出爆笑乌龙～你周末带娃一般去哪？",
            "tags": ["亲子Vlog", "母女爵士舞", "周末遛娃", "真实日常"],
        },
        "xiaohongshu": {
            "title": "周末带娃解锁母女爵士舞！顺便真实避雷烤肉",
            "desc": "13℃的周末，带女儿上了人生第一节母女爵士舞课。\n\n今日行程小记：\n- 上午：街舞教室酷飒合体，下课女儿认真说“我可以再往下教哦”\n- 中午：跳完舞吃烤肉，诚实记录这顿肉和菜不如以前新鲜，下次换一家\n- 彩蛋：路过商场按摩椅，女儿躺上去以为是游乐机，笑到停不下来\n\n运动完多巴胺拉满，和孩子一起解锁新体验真的好治愈～",
            "tags": ["周末Vlog", "亲子舞蹈", "母女日常", "带娃好去处", "真实探店"],
        },
        "shipinhao": {
            "title": "周末母女爵士舞初体验和日常记录",
            "desc": "13℃周末带女儿解锁人生第一次母女爵士舞，运动完多巴胺满满。课后一起吃饭、逛商场还闹了按摩椅小乌龙，把普通又温暖的一天记录下来。你周末会陪孩子一起运动吗？",
            "tags": ["周末Vlog", "亲子日常", "母女时光"],
        },
    },
    "2026-12-22_coffee_koubo": {
        "douyin": {
            "title": "4国水洗豆开卷变闭卷！奶茶悬赏还算错分笑不活了",
            "desc": "本来说好4国水洗咖啡豆轻松开卷品鉴，结果喝到一半当场打乱改成闭卷盲测！为了赢一杯奶茶全员各显神通，还有同事套双杯被当场抓包，计分甚至把4杯算出5分！这期咖啡干货和喜剧效果双双拉满，你盲喝能猜对几杯？",
            "tags": ["咖啡盲测", "水洗咖啡豆", "办公室日常", "手冲咖啡"],
        },
        "xiaohongshu": {
            "title": "4国水洗豆突袭闭卷盲测！奶茶悬赏太欢乐",
            "desc": "原定温和的4国水洗豆开卷品鉴，中途直接升级成闭卷大考！\n\n本集名场面：\n- 4款不同产区水洗豆同台对比，干净度与果酸风味差异很明显\n- 当场打乱顺序，猜中请喝奶茶引发全场胜负欲\n- 各种偷瞄杯底套双杯被抓包，结尾计分还出现4杯算出5分的小乌龙\n\n既能练味蕾又能看办公室欢乐日常，你平时能分辨不同产区的水洗豆吗？",
            "tags": ["咖啡盲测", "手冲咖啡", "水洗豆", "咖啡知识", "办公室日常"],
        },
        "shipinhao": {
            "title": "4国水洗咖啡豆突袭改闭卷盲测",
            "desc": "原本是4国水洗咖啡豆开卷品鉴，中途突然打乱改成闭卷盲测！猜中送奶茶激发全场热情，没想到中间抓包套双杯，最后算分还闹出小乌龙。一起来看看哪款水洗豆更讨喜。",
            "tags": ["咖啡盲测", "水洗咖啡", "办公室日常"],
        },
    },
    "2026-12-21_ruan_wanzi": {
        "douyin": {
            "title": "办公室煮两锅实测8款肉丸！冲着牛丸来结果鱼丸赢麻了",
            "desc": "为了测评这8款潮汕肉丸，办公室直接支起两口锅当晚餐！等焖煮5分钟期间，小助理记笔记竟引发一场日常拌嘴。两轮盲吃下来，冲着A级牛肉丸去的，没想到全员票选高人气选手居然是深海鱼丸！你吃火锅必点哪款丸子？",
            "tags": ["火锅丸子测评", "办公室吃播", "美食实测", "潮汕肉丸"],
        },
        "xiaohongshu": {
            "title": "办公室实测8款肉丸！深海鱼丸居然逆袭",
            "desc": "把公司变成火锅局，两锅一口气测评8款丸子！\n\n记忆点速览：\n- 第一锅：A级牛肉丸（紧实流油）、手工猪肉丸、深海鱼丸、香菇丸\n- 第二锅：特级猪肚丸（像猪肚鸡锅底！）、A级墨鱼丸、牛筋丸、紫菜丸（清甜像波力海苔）\n- 高光花絮：等待5分钟记笔记引发办公室拌嘴，“还没吃就气饱了”笑翻全场\n\n最后全员现场投票，又嫩又Q弹的深海鱼丸高票逆袭！你爱吃哪种火锅丸？",
            "tags": ["火锅测评", "办公室午餐", "美食试吃", "潮汕牛肉丸", "真实测评"],
        },
        "shipinhao": {
            "title": "办公室实测8款肉丸竟是它逆袭",
            "desc": "煮了两锅一口气测了8款肉丸当晚餐，等开锅5分钟还上演了办公室记笔记拌嘴喜剧。本以为A级牛肉丸稳赢，结果全员票选竟然被又嫩又Q弹的深海鱼丸抢了风头！",
            "tags": ["美食测评", "火锅丸子", "办公室日常"],
        },
    },
    "2026-12-18_materials": {
        "douyin": {
            "title": "5款网红冻干黑咖盲测挑战！喝一口大家表情绷不住了",
            "desc": "把5款常见冻干黑咖啡撕掉包装统一编号，办公室全员盲测！有喝出惊喜花果香的，也有让大家当场皱眉的吐槽瞬间。单杯成本从几毛到几块，真的越贵越好喝吗？评论区说说你常回购哪款冻干黑咖！",
            "tags": ["冻干黑咖啡", "咖啡盲测", "黑咖啡测评", "办公室日常"],
        },
        "xiaohongshu": {
            "title": "5款冻干黑咖盲测挑战！真实口感大揭秘",
            "desc": "平时赶时间常喝冻干黑咖，这期撕掉包装来场公平盲测！\n\n测评亮点：\n- 5款热门冻干黑咖统一水温冲泡，不看品牌纯凭口感\n- 逐杯记录香气、苦涩度与顺滑度，真实反差一眼看出\n- 附性价比对比，帮你选出日常早八不踩雷的那杯\n\n你平时早八会囤哪款冻干黑咖？欢迎交流口感～",
            "tags": ["黑咖啡测评", "冻干咖啡", "早八咖啡", "咖啡盲测", "真实测评"],
        },
        "shipinhao": {
            "title": "5款冻干黑咖啡办公室盲测对比",
            "desc": "把5款常见的冻干黑咖啡去掉标签统一编号，大家只凭味道打分评价。价格差了不少，真实口感反差也很明显，帮爱喝黑咖的朋友避避雷。你平时常喝哪一款？",
            "tags": ["冻干咖啡", "黑咖啡测评", "咖啡日常"],
        },
    },
    "2026-12-16_concert_vlog": {
        "douyin": {
            "title": "忙里偷闲看演唱会的一天！挥舞荧光棒把烦恼全甩掉",
            "desc": "从出发赶场到万人大合唱，这期用镜头记录下整场演唱会的治愈氛围！平时工作再忙，偶尔也需要一场现场演出给生活充充电。你最近一次去听谁的演唱会？评论区晒出来～",
            "tags": ["演唱会Vlog", "现场氛围", "日常记录", "治愈生活"],
        },
        "xiaohongshu": {
            "title": "奔赴一场演唱会！沉浸式记录治愈现场",
            "desc": "给忙碌的工作日按一下暂停键，去现场听一场期待已久的演唱会。\n\n一路从进场打卡拍到荧光棒星海，大合唱那一刻真的浑身起鸡皮疙瘩。有些快乐只有身在现场才能感受到。\n\n下一次想和重要的人去哪一场演出呢？",
            "tags": ["演唱会Vlog", "生活碎片", "现场Live", "日常记录", "周末去哪儿"],
        },
        "shipinhao": {
            "title": "奔赴演唱会现场记录治愈的夜晚",
            "desc": "忙里偷闲去看了一场期待已久的演唱会，从出发进场到挥舞荧光棒大合唱，现场氛围真的很治愈。生活需要偶尔松口气，记录下这发光的一晚。",
            "tags": ["演唱会", "生活Vlog", "日常记录"],
        },
    },
    "2026-12-15_coffee_koubo:ruan": {
        "douyin": {
            "title": "水洗日晒蜜处理厌氧差在哪？办公室盲闻盲喝测真章",
            "desc": "买咖啡豆总看到水洗、日晒、蜜处理、厌氧发酵，到底喝起来有什么区别？这期阮总带你边科普边在办公室实战盲闻盲喝！闻香阶段大家就已经分歧满满，哪款风味最讨喜？",
            "tags": ["咖啡知识", "咖啡豆处理法", "咖啡盲测", "手冲咖啡"],
        },
        "xiaohongshu": {
            "title": "一分钟分清咖啡豆四大处理法！实战盲测",
            "desc": "总被咖啡豆包装上的水洗、日晒、蜜处理、厌氧搞晕？\n\n这期用办公室盲闻+盲喝带大家直观感受：\n- 水洗：风味干净明亮，像清爽茶汤\n- 日晒：果香奔放，甜感更明显\n- 蜜处理：平衡柔和，带着淡淡糖甜\n- 厌氧：辨识度高，发酵感与香气层次突出\n\n看完下次选豆子再也不盲买啦，你最爱哪一类？",
            "tags": ["咖啡科普", "咖啡豆处理法", "手冲咖啡", "咖啡盲测", "选豆攻略"],
        },
        "shipinhao": {
            "title": "咖啡豆四大处理法办公室盲闻盲喝",
            "desc": "水洗、日晒、蜜处理、厌氧发酵这四种常见处理法到底怎么区分？我们在办公室直接用盲闻加盲喝做了一次直观对比，看完选豆更有底。你平时更偏爱哪种风格？",
            "tags": ["咖啡知识", "处理法对比", "手冲咖啡"],
        },
    },
    "2026-12-15_coffee_koubo:zhou": {
        "douyin": {
            "title": "周总带你盲测咖啡豆四大处理法！一闻干香就露馅了",
            "desc": "咖啡风味一半看产区，另一半全看处理法！周总亲自讲解水洗、日晒、蜜处理和厌氧发酵的核心差别，现场拉大家盲闻盲喝检验真功夫，结果笑点和干货齐飞。猜猜谁答对了全部？",
            "tags": ["咖啡科普", "咖啡豆处理法", "手冲咖啡", "咖啡测评"],
        },
        "xiaohongshu": {
            "title": "周总实测：4种咖啡豆处理法怎么一口喝懂",
            "desc": "咖啡新手必看的入门干货！周总从香气、酸质到发酵感，带大家拆解四大处理法：\n\n1. 水洗：干净清爽，突出风土本味\n2. 日晒：果甜饱满，香气更直接\n3. 蜜处理：圆润平衡，新手友好\n4. 厌氧处理：个性鲜明，记忆点强\n\n配合现场盲闻盲喝实战，喝懂真的不难～",
            "tags": ["咖啡入门", "咖啡豆处理法", "手冲咖啡", "咖啡干货", "盲测挑战"],
        },
        "shipinhao": {
            "title": "周总科普咖啡豆4大处理法区别",
            "desc": "水洗、日晒、蜜处理、厌氧发酵到底差在哪里？周总从干香、湿香到入口口感现场拆解，并和办公室小伙伴一起盲喝验证。想选对咖啡豆的朋友可以先收藏。",
            "tags": ["咖啡科普", "手冲咖啡", "咖啡豆"],
        },
    },
    "2026-12-10_coffee_koubo:ruan": {
        "douyin": {
            "title": "4款外卖美式PK自家现磨埃塞！全盲测结局有点意外",
            "desc": "平时点一杯外卖美式十几到几十块，和自家现磨手冲埃塞豆放一起全盲测，大家真能喝出来吗？阮总版实测揭秘价格与真实口感反差，看看哪杯性价比高到离谱！你平时点外卖美式还是自己冲？",
            "tags": ["美式咖啡测评", "咖啡盲测", "外卖咖啡", "现磨咖啡"],
        },
        "xiaohongshu": {
            "title": "4款外卖美式PK自家现磨！盲测太惊喜",
            "desc": "这期把常见4家连锁外卖美式和自家现磨埃塞放进同批盲测杯！\n\n全程不看品牌、只看香气和入口顺滑度：\n- 有的门店贵，但苦焦味偏重\n- 有的平价美式反而意外顺口\n- 自家现磨的花果香与回甘表现十分亮眼\n\n平时喜欢喝冰美式的朋友，你常点哪一家？",
            "tags": ["冰美式测评", "咖啡盲测", "外卖咖啡", "性价比咖啡", "日常喝咖啡"],
        },
        "shipinhao": {
            "title": "4款外卖美式PK自家现磨盲测",
            "desc": "把4款常见外卖美式和自家现磨埃塞豆放一起全盲测，不看牌子和价格，纯凭嘴喝出差异。没想到结果很有意思，花少钱也能喝到香醇好咖啡。",
            "tags": ["咖啡盲测", "美式咖啡", "咖啡日常"],
        },
    },
    "2026-12-10_coffee_koubo:zhou": {
        "douyin": {
            "title": "周总全盲测4款外卖美式VS现磨埃塞！谁真的值这个价",
            "desc": "同样是日常黑咖，十几块、三十几块的外卖美式和自家现磨埃塞豆同框PK！周总从香气、酸苦平衡到回甘逐杯点评，还有单杯成本拆解。你是外卖党还是自冲党？",
            "tags": ["美式咖啡测评", "咖啡盲测", "咖啡性价比", "手冲咖啡"],
        },
        "xiaohongshu": {
            "title": "周总盲评：4款外卖美式VS自家现磨埃塞",
            "desc": "不看价签不看牌子，把4款热门外卖美式和自家现磨埃塞放在一起做严谨盲测！\n\n对比维度：\n- 干湿香气层次\n- 入口酸苦平衡感\n- 尾韵回甘与干净度\n- 折算每杯真实成本\n\n喝完发现好喝并不完全等于高价，欢迎评论区聊聊你的口粮美式～",
            "tags": ["咖啡测评", "冰美式", "咖啡盲测", "自制咖啡", "性价比好物"],
        },
        "shipinhao": {
            "title": "周总盲测4款外卖美式对比现磨",
            "desc": "4款热门外卖美式和自家现磨埃塞豆同框盲测，逐杯拆解香气、口感与真实单杯成本。贵的未必更顺口，认真对比才能选到适合自己的日常口粮咖啡。",
            "tags": ["咖啡测评", "冰美式", "咖啡成本"],
        },
    },
    "2026-12-09_coffee_koubo": {
        "douyin": {
            "title": "巴西咖啡豆VS埃塞俄比亚！办公室全员盲测差距明显",
            "desc": "入门常听到的巴西豆和埃塞豆，放进盲测杯到底好不好区分？这期办公室全员上阵对比，坚果可可调和明亮花果香正面碰一碰！你更喜欢醇厚不酸还是清爽带果酸？",
            "tags": ["咖啡盲测", "巴西咖啡", "埃塞俄比亚咖啡", "手冲咖啡"],
        },
        "xiaohongshu": {
            "title": "巴西豆VS埃塞豆盲测！两种风格一眼懂",
            "desc": "新手选豆最常纠结的两大产区——巴西 vs 埃塞俄比亚，直接端上桌盲测对比！\n\n风格速记：\n- 巴西：坚果、巧克力感更稳，酸度温和顺口\n- 埃塞俄比亚：花香果酸更明亮，层次感跳脱\n\n其实没有高低之分，看你今天想喝哪一种心情～",
            "tags": ["咖啡盲测", "手冲咖啡", "巴西咖啡豆", "埃塞俄比亚", "咖啡入门"],
        },
        "shipinhao": {
            "title": "巴西豆与埃塞豆办公室盲测对比",
            "desc": "巴西咖啡豆和埃塞俄比亚咖啡豆到底差在哪？我们在办公室做了一场盲测挑战，一边醇厚坚果香，一边明亮花果调，喝一次就彻底记住了。你平时更偏爱哪一派？",
            "tags": ["咖啡盲测", "咖啡产区", "手冲咖啡"],
        },
    },
    "2026-12-07_coffee_koubo": {
        "douyin": {
            "title": "耶加雪菲浅中深烘怎么选？办公室杯测一口喝出差别",
            "desc": "同一支埃塞俄比亚耶加雪菲，浅烘、中烘、深烘到底谁更好喝？我们摆好三杯在办公室实战杯测，从花果酸甜到焦糖醇厚感受超直观！你买豆子习惯选什么烘焙度？",
            "tags": ["耶加雪菲", "咖啡烘焙度", "咖啡杯测", "手冲咖啡"],
        },
        "xiaohongshu": {
            "title": "耶加雪菲浅中深烘杯测！一张表选对口味",
            "desc": "很多朋友问同样是耶加雪菲，为什么喝起来差那么多？关键就在烘焙度！\n\n这期办公室实测对比：\n- 浅烘：花香果酸明亮，清爽像果汁\n- 中烘：酸甜平衡，日常喝很耐喝\n- 深烘：醇厚焦香，加奶拿铁也很合适\n\n按自己的口味选烘焙度，踩雷率直接降一大半～",
            "tags": ["耶加雪菲", "咖啡烘焙度", "咖啡杯测", "手冲咖啡", "选豆指南"],
        },
        "shipinhao": {
            "title": "耶加雪菲浅中深烘办公室杯测",
            "desc": "同一支埃塞俄比亚耶加雪菲，分别用浅烘、中烘、深烘做对比杯测。香气和酸苦变化非常明显，看完你就知道自己更适合买哪种烘焙度。",
            "tags": ["耶加雪菲", "咖啡杯测", "咖啡烘焙"],
        },
    },
    "2026-12-07_vlog": {
        "douyin": {
            "title": "母女俩的周末充实日常！慢下来陪孩子的一天真治愈",
            "desc": "把镜头留给普通又闪闪发光的周末！从出门到打卡干饭再到回家，每一帧都是热气腾腾的母女烟火气。你周末一般会怎么安排亲子时光？评论区聊聊～",
            "tags": ["亲子Vlog", "母女日常", "周末记录", "治愈生活"],
        },
        "xiaohongshu": {
            "title": "周末母女日常Vlog｜慢慢长大慢慢相爱",
            "desc": "记录和女儿度过的充实周末。\n\n不用赶行程，就是一起逛吃、聊天、笑到停不下来。长大很快，好在有镜头把这些小确幸都存下来了。\n\n愿每个平凡周末都过得温柔又闪亮～",
            "tags": ["周末Vlog", "母女日常", "生活碎片", "治愈系日常", "亲子时光"],
        },
        "shipinhao": {
            "title": "和女儿度过的温暖充实周末日常",
            "desc": "没有刻意的安排，就是记录下母女俩一起度过的周末一天。简单吃饭聊天，笑声不断，平凡的陪伴其实就已经很治愈了。",
            "tags": ["亲子Vlog", "周末日常", "母女时光"],
        },
    },
    "2026-12-03_coffee_koubo": {
        "douyin": {
            "title": "5款网红黑咖横评：从夯到拉真实测评不吹不黑",
            "desc": "一口气测完5款刷屏的网红黑咖啡，直接按口感真实排位！有惊喜回购款，也有让人意外的避雷款。爱喝黑咖的小伙伴先码住，说说你心里的宝藏黑咖是哪款？",
            "tags": ["黑咖啡测评", "网红咖啡横评", "真实测评", "咖啡推荐"],
        },
        "xiaohongshu": {
            "title": "5款网红黑咖横评！真实口感从夯到拉",
            "desc": "整理了最近大家问得最多的5款网红黑咖啡，统一条件逐杯横评！\n\n重点关注：\n- 闻香是否自然无香精感\n- 入口是否发酸尖锐或焦苦\n- 尾韵回甘与日常性价比\n\n不吹不黑真实反馈，帮你把钱花在真正好喝的黑咖上～",
            "tags": ["黑咖啡测评", "网红咖啡", "咖啡横评", "真实测评", "早八必备"],
        },
        "shipinhao": {
            "title": "5款网红黑咖啡横评真实口感对比",
            "desc": "把近期很火的5款黑咖啡凑在一起横评，不吹不黑从香气、酸苦度到性价比逐一记录。希望能帮平时爱喝黑咖的朋友少走弯路。",
            "tags": ["黑咖啡测评", "咖啡横评", "真实记录"],
        },
    },
}


def _store_path(root: Path) -> Path:
    return root / PUBLISH_COPY_STORE_REL


def _load_store(root: Path) -> Dict[str, Any]:
    p = _store_path(root)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_store(root: Path, data: Dict[str, Any]) -> None:
    p = _store_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _auto_generate_pack(item: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Fallback generator producing rule-compliant 3-platform copy for future videos."""
    raw_title = re.sub(r"[·•|｜].*$", "", str(item.get("title") or "新视频记录")).strip()
    raw_title = re.sub(r"[，,#＃]", " ", raw_title).strip()
    if not raw_title:
        raw_title = "新视频实测记录"
    is_vlog = item.get("category") == "vlog"
    if is_vlog:
        dy_tags = ["日常Vlog", "生活记录", "真实日常"]
        xhs_tags = ["日常Vlog", "生活碎片", "周末记录", "治愈日常"]
        sph_tags = ["日常Vlog", "生活记录"]
        dy_desc = f"记录下「{raw_title}」的真实片段，把平凡日子里的小确幸剪成一支视频。你平时喜欢怎么记录生活？"
        xhs_desc = f"这期记录的是「{raw_title}」。\n\n没有刻意摆拍，都是真实发生的小日常，希望带给你一点轻松好心情～"
        sph_desc = f"把「{raw_title}」这一天的真实画面整理成了视频，简单真实，也希望能给你带来一份好心情。"
    else:
        dy_tags = ["真实测评", "口播分享", "干货记录"]
        xhs_tags = ["真实测评", "好物实测", "口播干货", "避雷指南"]
        sph_tags = ["真实测评", "生活实测"]
        dy_desc = f"围绕「{raw_title}」做了一次不吹不黑的真实体验记录，把细节和感受一次讲清楚。你怎么看？评论区聊聊～"
        xhs_desc = f"这期分享「{raw_title}」的真实实测过程！\n\n重点帮大家把口感、细节和体感差拆开说清楚，看完少踩坑～"
        sph_desc = f"针对「{raw_title}」做了一次真实记录与对比，不吹不黑把实际感受分享出来，供大家参考。"

    dy_title = raw_title[:28]
    xhs_title = raw_title[:19]
    sph_title = re.sub(r"[，,#＃]", "", raw_title)[:15] or "真实生活实测记录"
    return {
        "douyin": {"title": dy_title, "desc": dy_desc, "tags": dy_tags},
        "xiaohongshu": {"title": xhs_title, "desc": xhs_desc, "tags": xhs_tags},
        "shipinhao": {"title": sph_title, "desc": sph_desc, "tags": sph_tags},
    }


def _resolve_base_pack(item: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], str]:
    proj_dir = str(item.get("project_dir") or "").strip()
    fn = str(item.get("filename") or "").lower()
    # Match speaker-specific variants when available (e.g., ruan / zhou)
    for token in ("comedy", "pro", "ruan", "zhou"):
        key = f"{proj_dir}:{token}"
        if token in fn and key in CURATED_PUBLISH_PACKS:
            return CURATED_PUBLISH_PACKS[key], "curated"
    if proj_dir in CURATED_PUBLISH_PACKS:
        return CURATED_PUBLISH_PACKS[proj_dir], "curated"
    return _auto_generate_pack(item), "auto"


def build_formatted_text(platform: str, data: Dict[str, Any]) -> str:
    title = str(data.get("title") or "").strip()
    desc = str(data.get("desc") or "").strip()
    tag_str = format_tags(platform, _norm_tags(data.get("tags") or []))
    parts = [p for p in (title, desc, tag_str) if p]
    return "\n\n".join(parts) if platform == "xiaohongshu" else "\n".join(parts)


def get_publish_copy_for_deliverable(item: Dict[str, Any], root: Path) -> Dict[str, Any]:
    rel_path = str(item.get("rel_path") or "").strip()
    store = _load_store(root)
    override = store.get(rel_path) if isinstance(store.get(rel_path), dict) else {}
    base_pack, source = _resolve_base_pack(item)
    customized = bool(override)

    result: Dict[str, Any] = {"source": "custom" if customized else source, "customized": customized}
    for plat in PLATFORM_ORDER:
        src_data = override.get(plat) if isinstance(override.get(plat), dict) else base_pack.get(plat, {})
        title = str(src_data.get("title") or "").strip()
        desc = str(src_data.get("desc") or "").strip()
        tags = _norm_tags(src_data.get("tags") or [])
        payload = {"title": title, "desc": desc, "tags": tags}
        payload["tags_text"] = format_tags(plat, tags)
        payload["validation"] = validate_platform_copy(plat, payload)
        payload["full_text"] = build_formatted_text(plat, payload)
        result[plat] = payload
    return result


def save_deliverable_publish_copy(
    root: Path,
    rel_path: str,
    platform: Optional[str] = None,
    title: Optional[str] = None,
    desc: Optional[str] = None,
    tags: Any = None,
    platforms: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    clean_rel = str(rel_path or "").strip()
    if not clean_rel:
        raise ValueError("缺少视频路径 rel_path")
    store = _load_store(root)
    cur = store.get(clean_rel) if isinstance(store.get(clean_rel), dict) else {}

    def _clean_entry(d: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "title": str(d.get("title") or "").strip(),
            "desc": str(d.get("desc") or "").strip(),
            "tags": _norm_tags(d.get("tags") or []),
        }

    if isinstance(platforms, dict):
        for p, pdata in platforms.items():
            if p in PLATFORM_ORDER and isinstance(pdata, dict):
                cur[p] = _clean_entry(pdata)
    elif platform in PLATFORM_ORDER:
        cur[platform] = _clean_entry({"title": title, "desc": desc, "tags": tags})
    else:
        raise ValueError("无效的平台参数")

    store[clean_rel] = cur
    _save_store(root, store)

    # Return hydrated publish copy using a minimal item stub
    parts = Path(clean_rel).parts
    proj_dir = parts[1] if len(parts) >= 3 and parts[0] == "output" else ""
    stub = {"rel_path": clean_rel, "project_dir": proj_dir, "filename": Path(clean_rel).name}
    return get_publish_copy_for_deliverable(stub, root)


def reset_deliverable_publish_copy(root: Path, rel_path: str) -> Dict[str, Any]:
    clean_rel = str(rel_path or "").strip()
    store = _load_store(root)
    if clean_rel in store:
        del store[clean_rel]
        _save_store(root, store)
    parts = Path(clean_rel).parts
    proj_dir = parts[1] if len(parts) >= 3 and parts[0] == "output" else ""
    stub = {"rel_path": clean_rel, "project_dir": proj_dir, "filename": Path(clean_rel).name}
    return get_publish_copy_for_deliverable(stub, root)
