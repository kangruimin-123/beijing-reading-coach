import csv
import json
import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

ROOT = Path("/Users/kangruimin/Documents/New project")
SOURCE = ROOT / "outputs" / "beijing_reading_master"
OUT = ROOT / "beijing-reading-coach" / "src" / "data"

PDFS = [
    Path("/Users/kangruimin/Downloads/2026北京初三二模英语（合集版）.pdf"),
    Path("/Users/personal/倪子骁中考/真题作业7-12/L12作业-2024北京东城初三二模英语.pdf"),
    Path("/Users/personal/倪子骁中考/真题作业7-12/L10作业-2025北京西城初三二模英语.pdf"),
    Path("/Users/personal/倪子骁中考/真题作业7-12/L8作业-2024北京东城初三一模英语.pdf"),
    Path("/Users/personal/倪子骁中考/真题作业7-12/L7作业-2024北京朝阳初三一模英语.pdf"),
    Path("/Users/personal/倪子骁中考/真题作业7-12/L11作业-2025北京昌平初三二模英语.pdf"),
    Path("/Users/personal/倪子骁中考/真题作业7-12/L9作业-2024北京石景山初三一模英语.pdf"),
]

STOPWORDS = set("""
the a an and or but if to of in on for with from by as at is are was were be been being have has had do does did
this that these those it its they them their there here we us our you your he she his her who which what when where why how
can could should would may might will just also more most many much some any each other one two three four first second third
about into after before over under out up down not no so than then because while although though however
""".split())

IPA_FALLBACKS = {
    "research": "/rɪˈsɜːtʃ/",
    "evidence": "/ˈevɪdəns/",
    "technology": "/tekˈnɒlədʒi/",
    "environment": "/ɪnˈvaɪrənmənt/",
    "challenge": "/ˈtʃælɪndʒ/",
}

CATEGORY_RULES = [
    ("AI科技", ["ai", "technology", "digital", "robot", "smart", "device", "system", "platform", "algorithm"]),
    ("心理成长", ["happy", "emotion", "stress", "mind", "confidence", "resilience", "mental", "growth"]),
    ("教育成长", ["school", "student", "learn", "skill", "practice", "goal", "academic", "teacher"]),
    ("科学研究", ["research", "study", "scientist", "data", "experiment", "evidence", "result"]),
    ("环保生态", ["environment", "climate", "energy", "animal", "wildlife", "ocean", "pollution", "green"]),
    ("医疗健康", ["health", "patient", "medicine", "treatment", "care", "injury", "therapy"]),
    ("网络媒体", ["media", "online", "fake", "news", "video", "internet", "source"]),
]

STRUCTURE_TYPES = {
    "C": ["科普说明文", "AI科技案例文", "社会问题说明文"],
    "D": ["观点论证型", "提出概念型", "利弊分析型"],
}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def extract_text(path):
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def normalize_text(text):
    text = re.sub(r"第\s*\d+\s*页/共\s*\d+\s*页", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in parts if 25 <= len(s.strip()) <= 220 and re.search(r"[A-Za-z]", s)]


def source_name(path):
    name = path.stem
    name = name.replace("作业-", "").replace("英语", "")
    return name


def read_existing_vocab():
    rows = []
    csv_path = SOURCE / "beijing_reading_master_print.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            word = (row.get("english") or "").strip()
            chinese = (row.get("chinese") or "").strip()
            if not word or not chinese:
                continue
            rows.append({
                "word": word,
                "meaning": chinese,
                "phonetic": (row.get("phonetic") or "").strip(),
                "category": (row.get("category") or "阅读高频").strip(),
                "type": (row.get("record_type") or "词条").strip(),
                "level": "A 必背" if row.get("record_type") == "核心词" else "B 高频",
            })
    data = json.loads((SOURCE / "reading_master_data.json").read_text(encoding="utf-8"))
    for item in data.get("questionStems", []):
        rows.append({"word": item[1], "meaning": item[2], "phonetic": "", "category": "文章题干", "type": "题干", "level": "A 必背"})
    return rows


def infer_category(word, context=""):
    target = f"{word} {context}".lower()
    for category, keys in CATEGORY_RULES:
        if any(k in target for k in keys):
            return category
    return "阅读高频"


def supplement_vocab(rows, pdf_texts):
    seen = {r["word"].lower() for r in rows}
    corpus = " ".join(pdf_texts.values()).lower()
    tokens = re.findall(r"[a-z][a-z-]{3,}", corpus)
    counts = Counter(t for t in tokens if t not in STOPWORDS and not t.isdigit())
    for word, _count in counts.most_common(900):
        if len(rows) >= 499:
            break
        if word in seen:
            continue
        seen.add(word)
        rows.append({
            "word": word,
            "meaning": guess_meaning(word),
            "phonetic": IPA_FALLBACKS.get(word, ""),
            "category": infer_category(word),
            "type": "PDF补充词",
            "level": "C 认识即可",
        })
    return rows[:499]


def guess_meaning(word):
    dictionary = {
        "ability": "能力", "activity": "活动", "community": "社区", "creative": "有创造力的",
        "different": "不同的", "important": "重要的", "information": "信息", "kindness": "善意",
        "knowledge": "知识", "meaning": "含义", "problem": "问题", "purpose": "目的",
        "reason": "原因", "support": "支持；帮助", "understand": "理解", "experience": "经历",
        "change": "改变", "healthy": "健康的", "natural": "自然的", "provide": "提供",
    }
    return dictionary.get(word, "阅读高频词")


def choose_example(word, all_sentences):
    lw = word.lower()
    for source, sent in all_sentences:
        if re.search(rf"\b{re.escape(lw)}\b", sent.lower()):
            return sent, source, "PDF原文句"
    return f"Students should understand how {word} helps explain the main idea of a reading passage.", "教学改写句", "教学改写句"


def classify_article(text, piece):
    lower = text.lower()
    if piece == "C":
        if any(k in lower for k in ["robot", "ai", "technology", "digital", "smart"]):
            return "AI科技案例文"
        if any(k in lower for k in ["social media", "fake news", "online", "problem"]):
            return "社会问题说明文"
        return "科普说明文"
    if any(k in lower for k in ["concept", "called", "means", "ptg", "toughness", "mindfulness"]):
        return "提出概念型"
    if any(k in lower for k in ["however", "on the other hand", "while", "but", "whether"]):
        return "利弊分析型"
    return "观点论证型"


def structure_for(article_type):
    mapping = {
        "科普说明文": ["提出现象", "解释原理", "实验/研究", "现实应用", "总结意义"],
        "AI科技案例文": ["提出科技", "案例1", "案例2", "案例3", "总结影响"],
        "社会问题说明文": ["提出问题", "分析原因", "说明危害", "提出办法", "总结提醒"],
        "观点论证型": ["提出问题", "作者观点", "理由1", "理由2", "理由3", "结论"],
        "提出概念型": ["提出概念", "解释概念", "研究证明", "具体方法", "总结升华"],
        "利弊分析型": ["提出问题", "支持观点", "反对观点", "专家意见", "作者结论"],
    }
    return mapping.get(article_type, ["提出主题", "解释说明", "举例说明", "总结观点"])


def extract_articles(pdf_texts):
    articles = []
    report = []
    for path, text in pdf_texts.items():
        clean = normalize_text(text)
        source = source_name(Path(path))
        for piece in ["C", "D"]:
            body = find_piece_body(clean, piece)
            if not body:
                report.append({"source": source, "piece": piece, "status": "待复核", "reason": "未能高可信定位篇目标记"})
                continue
            qs = re.findall(r"\b(3[0-9]|2[7-9])[\.\．]\s*([^?。]{8,120}\?)", body)
            body_no_questions = re.split(r"\b(2[7-9]|3[0-9])[\.\．]", body)[0].strip()
            paras = split_paragraphs(body_no_questions)
            if len(paras) < 3 or len(qs) < 3:
                report.append({"source": source, "piece": piece, "status": "待复核", "reason": f"段落{len(paras)}题干{len(qs)}不足"})
                continue
            article_type = classify_article(body_no_questions, piece)
            funcs = structure_for(article_type)
            topic = infer_topic(body_no_questions, piece)
            article_id = f"{slug(source)}-{piece.lower()}"
            articles.append({
                "id": article_id,
                "source": source,
                "piece": f"{piece}篇",
                "topic": topic,
                "articleType": article_type,
                "paragraphs": [{"index": i + 1, "function": funcs[min(i, len(funcs) - 1)], "text": p[:520]} for i, p in enumerate(paras[:6])],
                "structure": " → ".join(funcs),
                "authorView": infer_author_view(article_type, topic),
                "commonQuestions": infer_common_questions(piece, article_type),
                "questionStems": [q[1].strip() for q in qs[:5]],
            })
            report.append({"source": source, "piece": piece, "status": "入库", "reason": f"{len(paras)}段，{len(qs)}题"})
    return articles, report


def find_piece_body(clean, piece):
    markers = [m.start() for m in re.finditer(rf"\b{piece}\b\s+(?=[A-Z“])", clean)]
    candidates = []
    for start in markers:
        if piece == "C":
            next_match = re.search(r"\bD\b\s+(?=[A-Z“])", clean[start + 1:])
            if not next_match:
                continue
            end = start + 1 + next_match.start()
        else:
            next_match = re.search(r"四、阅读表达|第二部分|参考答案|知识运用", clean[start + 1:])
            end = start + 1 + next_match.start() if next_match else min(len(clean), start + 6500)
        body = clean[start:end].strip()
        q_count = len(re.findall(r"\b(3[0-9]|2[7-9])[\.\．]\s*([^?。]{8,120}\?)", body))
        alpha_count = len(re.findall(r"[A-Za-z]", body))
        if alpha_count > 1200 and q_count >= 3:
            candidates.append((q_count, alpha_count, body))
    if not candidates:
        return ""
    candidates.sort(reverse=True)
    return candidates[0][2]


def split_paragraphs(text):
    raw = re.split(r"(?<=[.!?])\s+(?=[A-Z“])", text)
    paras = []
    buf = []
    for s in raw:
        buf.append(s)
        if len(" ".join(buf)) > 230:
            paras.append(" ".join(buf).strip())
            buf = []
    if buf:
        paras.append(" ".join(buf).strip())
    return [p for p in paras if len(p) > 80]


def infer_topic(text, piece):
    lower = text.lower()
    if "robot" in lower:
        return "机器人与科技应用"
    if "happiness" in lower or "kindness" in lower:
        return "心理成长与幸福感"
    if "environment" in lower or "animal" in lower or "ocean" in lower:
        return "环保生态与自然科学"
    if "social media" in lower or "fake news" in lower:
        return "网络媒体与信息判断"
    if "school" in lower or "student" in lower:
        return "教育成长与学习能力"
    return "C篇科普说明" if piece == "C" else "D篇观点议论"


def infer_author_view(article_type, topic):
    if article_type == "利弊分析型":
        return f"作者倾向于综合看待{topic}，强调基于证据作判断。"
    if article_type == "提出概念型":
        return f"作者希望读者理解{topic}背后的概念，并把方法用于现实问题。"
    return f"作者通过材料说明{topic}的重要性，并提醒读者关注文章主旨而非单个例子。"


def infer_common_questions(piece, article_type):
    base = ["细节题", "主旨题", "词义猜测题"]
    if piece == "D":
        base.extend(["推理题", "作者观点题"])
    if article_type in ["提出概念型", "观点论证型"]:
        base.append("作者意图题")
    return base


def sentence_breakdowns(articles):
    rows = []
    targets = ["that", "which", "although", "because", "using", "used", "however", "while"]
    for article in articles:
        for sent in sentences(" ".join(p["text"] for p in article["paragraphs"])):
            lower = sent.lower()
            if not any(t in lower for t in targets):
                continue
            rows.append(build_sentence_row(article, sent))
            if len(rows) >= 95:
                return rows
    return rows


def build_sentence_row(article, sent):
    lower = sent.lower()
    if "that" in lower:
        stype, hint = "宾语从句", "看到 that，先找前面的谓语，再判断 that 后面是说明内容。"
    elif "which" in lower or "who" in lower:
        stype, hint = "定语从句", "看到 which/who，先把修饰部分括起来，再找主干。"
    elif "although" in lower or "because" in lower or "while" in lower:
        stype, hint = "状语从句", "先识别让步、原因或对比，再回到主句。"
    elif "using" in lower:
        stype, hint = "非谓语结构", "句首 V-ing 通常表示方式或背景。"
    elif "used" in lower:
        stype, hint = "被动语态", "be done 或过去分词提示被动或修饰。"
    else:
        stype, hint = "并列结构", "找 and/but/however 前后的并列或转折关系。"
    main = re.split(r"\bthat\b|\bwhich\b|\balthough\b|\bbecause\b|\bwhile\b|,", sent, flags=re.I)[0].strip()
    return {
        "id": f"sent-{len(sent)}-{slug(sent)[:20]}",
        "articleId": article["id"],
        "keyword": article["topic"],
        "sentence": sent,
        "translation": "结合上下文理解该句核心含义。",
        "mainStructure": main if main.endswith(".") else main + ".",
        "modifier": "从连接词或插入成分开始，先括起来，再回到主句。",
        "type": stype,
        "explanation": f"该句来自{article['source']} {article['piece']}，服务于文章的“{article['articleType']}”结构。",
        "studentTip": hint,
    }


def question_stems():
    return [
        {"stem": "What is the passage mainly about?", "meaning": "文章主要讲什么？", "type": "主旨题", "keyword": "mainly about", "action": "看全文主题"},
        {"stem": "Which is the best title?", "meaning": "最佳标题是什么？", "type": "标题题", "keyword": "best title", "action": "找主题+态度"},
        {"stem": "What can we learn from the passage?", "meaning": "从文章中可以知道什么？", "type": "推理题", "keyword": "learn", "action": "原文信息+合理推断"},
        {"stem": "The writer probably agrees that...", "meaning": "作者可能同意什么？", "type": "观点题", "keyword": "probably agrees", "action": "找作者观点"},
        {"stem": "What is the writer's main purpose?", "meaning": "作者主要目的是什么？", "type": "作者意图题", "keyword": "main purpose", "action": "看结尾和全文态度"},
        {"stem": "The word XXX is closest in meaning to...", "meaning": "XXX 最接近什么意思？", "type": "词义猜测题", "keyword": "closest in meaning", "action": "看上下文"},
        {"stem": "What does the underlined word refer to?", "meaning": "划线词指代什么？", "type": "指代题", "keyword": "refer to", "action": "往前找最近合理名词"},
        {"stem": "Why does the writer mention this example?", "meaning": "作者为什么提到这个例子？", "type": "例证作用题", "keyword": "example", "action": "看例子支撑的观点"},
    ]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pdf_texts = {str(p): extract_text(p) for p in PDFS if p.exists()}
    all_sentences = []
    for path, text in pdf_texts.items():
        for sent in sentences(normalize_text(text)):
            all_sentences.append((source_name(Path(path)), sent))

    vocab = supplement_vocab(read_existing_vocab(), pdf_texts)
    enriched = []
    for i, item in enumerate(vocab, 1):
        example, source, example_type = choose_example(item["word"], all_sentences)
        enriched.append({
            "id": f"v{i:03d}",
            **item,
            "example": example,
            "exampleSource": source,
            "exampleType": example_type,
        })

    articles, report = extract_articles(pdf_texts)
    sent_rows = sentence_breakdowns(articles)
    payload = {
        "vocabItems": enriched,
        "articles": articles,
        "sentenceBreakdowns": sent_rows,
        "questionStems": question_stems(),
        "extractionReport": report,
        "meta": {
            "vocabCount": len(enriched),
            "articleCount": len(articles),
            "reviewCount": sum(1 for r in report if r["status"] != "入库"),
        },
    }
    ts = "export const readingCoachData = " + json.dumps(payload, ensure_ascii=False, indent=2) + " as const;\n"
    (OUT / "readingCoachData.ts").write_text(ts, encoding="utf-8")
    (OUT / "extraction_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["meta"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
