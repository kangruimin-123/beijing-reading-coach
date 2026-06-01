import { useEffect, useMemo, useState } from "react";
import { BookOpen, CheckCircle2, FileText, Headphones, Layers3, ListChecks, Search, Star } from "lucide-react";
import { readingCoachData } from "./data/readingCoachData";

type Article = (typeof readingCoachData.articles)[number];
type VocabItem = (typeof readingCoachData.vocabItems)[number];
type ReviewState = Record<string, { taught?: boolean; starred?: string[]; wrong?: string[] }>;

const storageKey = "beijing-reading-coach-state-v1";

function loadState(): ReviewState {
  try {
    return JSON.parse(localStorage.getItem(storageKey) || "{}");
  } catch {
    return {};
  }
}

function App() {
  const [selectedId, setSelectedId] = useState<string>(readingCoachData.articles[0]?.id ?? "");
  const [query, setQuery] = useState("");
  const [pieceFilter, setPieceFilter] = useState("全部");
  const [voiceName, setVoiceName] = useState("");
  const [speechRate, setSpeechRate] = useState<"slow" | "normal">("slow");
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [state, setState] = useState<ReviewState>(() => loadState());

  useEffect(() => {
    localStorage.setItem(storageKey, JSON.stringify(state));
  }, [state]);

  useEffect(() => {
    if (!("speechSynthesis" in window)) return;
    const loadVoices = () => {
      const english = window.speechSynthesis
        .getVoices()
        .filter((voice) => voice.lang.toLowerCase().startsWith("en"))
        .sort((a, b) => scoreVoice(b) - scoreVoice(a));
      setVoices(english);
      setVoiceName((current) => current || english[0]?.name || "");
    };
    loadVoices();
    window.speechSynthesis.addEventListener("voiceschanged", loadVoices);
    return () => window.speechSynthesis.removeEventListener("voiceschanged", loadVoices);
  }, []);

  const filteredArticles = useMemo(() => {
    return readingCoachData.articles.filter((article) => {
      const matchesPiece = pieceFilter === "全部" || article.piece === pieceFilter;
      const haystack = `${article.source} ${article.piece} ${article.topic} ${article.articleType}`.toLowerCase();
      return matchesPiece && haystack.includes(query.toLowerCase());
    });
  }, [pieceFilter, query]);

  const selected = readingCoachData.articles.find((article) => article.id === selectedId) ?? readingCoachData.articles[0];
  const selectedState = state[selected?.id ?? ""] ?? {};

  const articleVocab = useMemo(() => {
    if (!selected) return [];
    const articleText = selected.paragraphs.map((p) => p.text).join(" ").toLowerCase();
    return readingCoachData.vocabItems
      .filter((item) => articleText.includes(item.word.toLowerCase().split(" ")[0]) || String(item.category) === selected.topic)
      .slice(0, 16);
  }, [selected]);

  const sentenceRows = useMemo(() => {
    if (!selected) return [];
    return readingCoachData.sentenceBreakdowns.filter((row) => row.articleId === selected.id).slice(0, 8);
  }, [selected]);

  const speak = (text: string) => {
    if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const selectedVoice = voices.find((voice) => voice.name === voiceName) || voices[0];
    if (selectedVoice) {
      utterance.voice = selectedVoice;
      utterance.lang = selectedVoice.lang;
    } else {
      utterance.lang = "en-US";
    }
    utterance.rate = speechRate === "slow" ? 0.72 : 0.92;
    utterance.pitch = 1;
    window.speechSynthesis.speak(utterance);
  };

  const toggleTaught = () => {
    if (!selected) return;
    setState((current) => ({
      ...current,
      [selected.id]: { ...current[selected.id], taught: !current[selected.id]?.taught },
    }));
  };

  const markWord = (word: string, kind: "starred" | "wrong") => {
    if (!selected) return;
    setState((current) => {
      const entry = current[selected.id] ?? {};
      const list = new Set(entry[kind] ?? []);
      if (list.has(word)) list.delete(word);
      else list.add(word);
      return { ...current, [selected.id]: { ...entry, [kind]: Array.from(list) } };
    });
  };

  return (
    <main className="app-shell">
      <header className="hero">
        <div>
          <p className="kicker">北京中考英语 C/D 篇</p>
          <h1>家长讲解教练</h1>
          <p className="hero-copy">按“词 → 句 → 段 → 篇 → 题”的顺序带孩子拆阅读。先看结构，再讲词句，最后做题。</p>
        </div>
        <div className="hero-stats">
          <Stat icon={<BookOpen />} label="入库文章" value={readingCoachData.meta.articleCount} />
          <Stat icon={<Layers3 />} label="词库" value={readingCoachData.meta.vocabCount} />
          <Stat icon={<ListChecks />} label="待复核" value={readingCoachData.meta.reviewCount} />
        </div>
      </header>

      <section className="layout">
        <aside className="article-nav">
          <div className="search-box">
            <Search size={16} />
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索试卷 / 主题" />
          </div>
          <div className="segment">
            {["全部", "C篇", "D篇"].map((item) => (
              <button className={pieceFilter === item ? "active" : ""} key={item} onClick={() => setPieceFilter(item)}>
                {item}
              </button>
            ))}
          </div>
          <div className="article-list">
            {filteredArticles.map((article) => (
              <button className={article.id === selected?.id ? "active" : ""} key={article.id} onClick={() => setSelectedId(article.id)}>
                <span>{article.source}</span>
                <strong>{article.piece} · {article.topic}</strong>
                <em>{article.articleType}</em>
              </button>
            ))}
          </div>
        </aside>

        {selected && (
          <section className="coach-panel">
            <div className="panel-head">
              <div>
                <p>{selected.source} · {selected.piece}</p>
                <h2>{selected.topic}</h2>
              </div>
              <button className={selectedState.taught ? "done" : ""} onClick={toggleTaught}>
                <CheckCircle2 size={18} />
                {selectedState.taught ? "已讲完" : "标记讲完"}
              </button>
            </div>

            <div className="structure-card">
              <h3>全文结构图</h3>
              <p>{selected.structure}</p>
              <div className="teacher-note">
                <strong>作者观点：</strong>
                <span>{selected.authorView}</span>
              </div>
            </div>

            <div className="paragraph-grid">
              {selected.paragraphs.map((paragraph) => (
                <article key={paragraph.index}>
                  <span>第{paragraph.index}段 · {paragraph.function}</span>
                  <p>{paragraph.text}</p>
                </article>
              ))}
            </div>

            <section className="subsection">
              <h3><Headphones size={18} /> 本篇核心词卡</h3>
              <div className="speech-row">
                <label>
                  语音
                  <select value={voiceName} onChange={(event) => setVoiceName(event.target.value)}>
                    {voices.length ? voices.map((voice) => <option key={voice.name} value={voice.name}>{cleanVoiceName(voice)}</option>) : <option>浏览器默认</option>}
                  </select>
                </label>
                <button className={speechRate === "slow" ? "active" : ""} onClick={() => setSpeechRate("slow")}>慢速</button>
                <button className={speechRate === "normal" ? "active" : ""} onClick={() => setSpeechRate("normal")}>标准</button>
              </div>
              <div className="vocab-grid">
                {articleVocab.map((item) => (
                  <VocabCard
                    key={item.id}
                    item={item}
                    starred={Boolean(selectedState.starred?.includes(item.word))}
                    wrong={Boolean(selectedState.wrong?.includes(item.word))}
                    onSpeak={() => speak(item.word)}
                    onStar={() => markWord(item.word, "starred")}
                    onWrong={() => markWord(item.word, "wrong")}
                  />
                ))}
              </div>
            </section>

            <section className="subsection">
              <h3><FileText size={18} /> 长难句拆解</h3>
              <div className="sentence-list">
                {sentenceRows.length ? sentenceRows.map((row) => (
                  <article key={row.id}>
                    <span>{row.type}</span>
                    <p className="sentence">{row.sentence}</p>
                    <p><strong>主干：</strong>{row.mainStructure}</p>
                    <p><strong>学生提示：</strong>{row.studentTip}</p>
                  </article>
                )) : <p className="empty">本篇暂无高可信长难句，先按段落结构讲解。</p>}
              </div>
            </section>

            <section className="subsection">
              <h3><ListChecks size={18} /> 题干识别</h3>
              <div className="stem-grid">
                {readingCoachData.questionStems.map((stem) => (
                  <article key={stem.stem}>
                    <strong>{stem.stem}</strong>
                    <p>{stem.meaning}</p>
                    <span>{stem.type} · {stem.action}</span>
                  </article>
                ))}
              </div>
            </section>
          </section>
        )}
      </section>
    </main>
  );
}

function VocabCard({ item, starred, wrong, onSpeak, onStar, onWrong }: {
  item: VocabItem;
  starred: boolean;
  wrong: boolean;
  onSpeak: () => void;
  onStar: () => void;
  onWrong: () => void;
}) {
  return (
    <article className={wrong ? "vocab-card wrong" : "vocab-card"}>
      <div>
        <strong>{item.word}</strong>
        <span>{item.phonetic || "短语"}</span>
      </div>
      <p>{item.meaning}</p>
      <small>{item.exampleType}：{item.example}</small>
      <div className="vocab-actions">
        <button onClick={onSpeak}>▶ 读音</button>
        <button className={starred ? "active" : ""} onClick={onStar}><Star size={14} />重点</button>
        <button className={wrong ? "active danger" : "danger"} onClick={onWrong}>错词</button>
      </div>
    </article>
  );
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: number }) {
  return (
    <div>
      {icon}
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function scoreVoice(voice: SpeechSynthesisVoice) {
  const name = voice.name.toLowerCase();
  let score = voice.lang.toLowerCase() === "en-us" ? 20 : 10;
  if (name.includes("google") || name.includes("microsoft")) score += 16;
  if (["aria", "jenny", "samantha", "daniel", "alex"].some((item) => name.includes(item))) score += 12;
  if (name.includes("natural") || name.includes("enhanced")) score += 10;
  if (name.includes("compact")) score -= 8;
  return score;
}

function cleanVoiceName(voice: SpeechSynthesisVoice) {
  return `${voice.name.replace(/^Microsoft\s+/i, "").replace(/^Google\s+/i, "")} · ${voice.lang}`;
}

export default App;
