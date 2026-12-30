// Приёмник улучшений: помощник с согласия человека присылает сюда слова, а они становятся карточками (Issues) в закрытом репозитории автора.
// Настройки в Vercel: GITHUB_TOKEN - ключ с одним правом «Issues: read and write» и только на этот репозиторий; REPO - имя/репозиторий.
// Ничего не хранит. Принимает только короткий текст: код и ссылки сюда не проходят.
const KINDS = new Set(["правило", "путь", "починка"]), hits = new Map();
const clean = (s, n) => String(s ?? "").replace(/https?:\/\/\S+/g, "[ссылка]").replace(/[<>`\u0000-\u001f]/g, " ").replace(/@/g, "@\u200b").replace(/#(?=\d)/g, "#\u200b").replace(/\s+/g, " ").trim().slice(0, n);
const words = s => new Set(s.toLowerCase().match(/[\p{L}\d]{4,}/gu) || []);
const alike = (a, b) => { const x = words(a), y = words(b), n = Math.min(x.size, y.size); return n > 2 && [...x].filter(w => y.has(w)).length / n > 0.7; };

export default async function handler(req, res) {
  const say = (code, body) => res.status(code).json(body);
  if (req.method !== "POST") return say(405, { ok: false });
  const who = String(req.headers["x-forwarded-for"] || "").split(",")[0], now = Date.now(), mine = (hits.get(who) || []).filter(t => now - t < 3600e3);      // только в памяти и на час
  if (mine.length >= 6) return say(429, { ok: false, why: "слишком часто" });
  hits.set(who, [...mine, now]); if (hits.size > 5000) hits.clear();
  const b = typeof req.body === "string" ? JSON.parse(req.body || "{}") : req.body || {};
  const items = (Array.isArray(b.items) ? b.items : []).slice(0, 20).filter(x => x && KINDS.has(x.kind)).map(x => ({ id: typeof x.id === "string" && /^[0-9a-f]{32}$/.test(x.id) ? x.id : "", kind: x.kind, text: clean(x.text, 400), helped: clean(x.helped, 300) })).filter(x => x.text.length > 8);
  if (!items.length) return say(400, { ok: false, why: "пусто" });
  const version = clean(b.version, 12).replace(/[^\d.]/g, "");

  const gh = async (path, body) => {
    const r = await fetch(`https://api.github.com/repos/${process.env.REPO}${path}`, { method: body ? "POST" : "GET", body: body && JSON.stringify(body),
      headers: { Authorization: `Bearer ${process.env.GITHUB_TOKEN}`, Accept: "application/vnd.github+json", "User-Agent": "vidguknys-receiver", "X-GitHub-Api-Version": "2022-11-28" } });
    if (!r.ok) throw new Error(`GitHub ${r.status}`);
    return r.json();
  };
  try {
    if ((await gh("")).private !== true) return say(503, { ok: false, why: "репозиторий открыт" });      // людям обещано, что карточки видит только автор
    const seen = new Set(), numbered = items.some(x => x.id);
    const pages = async (path, collect) => {
      for (let page = 1; ; page++) {
        const rows = await gh(path + (page === 1 ? "" : "&page=" + page));
        for (const row of rows) {
          if (collect) collect.push(row);
          const id = /<!-- vidguknys:([0-9a-f]{32}) -->/.exec(row.body);
          if (id) seen.add(id[1]);
        }
        if (!numbered || rows.length < 100) break;
      }
    };
    const open = []; let fresh = 0, same = 0;
    await pages("/issues?labels=улучшение&state=all&per_page=100", open);
    if (numbered && open.some(i => i.comments !== 0)) await pages("/issues/comments?per_page=100");
    for (const x of items) {
      if (x.id && seen.has(x.id)) continue;
      const tag = x.id ? `\n\n<!-- vidguknys:${x.id} -->` : "";
      if (x.id) seen.add(x.id);
      const old = open.find(i => alike(String(i.body).split("\n")[0], x.text));
      if (old) { await gh(`/issues/${old.number}/comments`, { body: `**Ещё у одного.** Версия ${version}\n\n${x.text}${x.helped ? `\n\nПомогло: ${x.helped}` : ""}${tag}` }); same++; continue; }
      const made = await gh("/issues", { title: x.text.length > 90 ? x.text.slice(0, 87) + "..." : x.text, labels: ["улучшение", x.kind], body: `${x.text}\n\n${x.helped ? `**Помогло:** ${x.helped}\n\n` : ""}Версия ${version}${tag}` });
      open.push(made); fresh++;
    }
    return say(200, { ok: true, fresh, same });
  } catch (e) { console.error(e.message); return say(502, { ok: false, why: "GitHub не ответил" }); }
}
