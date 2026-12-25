use crate::domain::*;
use std::collections::HashSet;
const JSON: &str = "application/json; charset=utf-8";
const HTML: &str = "text/html; charset=utf-8";
fn arr(v: &[String]) -> String { format!("[{}]", v.join(",")) }
fn col(r: &[String], i: usize) -> &str { r.get(i).map(String::as_str).unwrap_or("") }
fn overview_json(r: &Repo) -> String { format!(r#"{{"engine":"rust-std","version":"2.0.0-rust","roles":{},"manuscripts":{},"sources":{},"stories":{},"rehearsal_logs":{}}}"#, r.roles().len(), r.manuscripts().len(), parse_sources(&r.root).len(), read_tsv(&r.tsv("rust_stories.tsv")).len(), read_tsv(&r.tsv("rust_rehearsal.tsv")).len()) }
fn manuscripts_json(r: &Repo) -> String { arr(&r.manuscripts().iter().map(|p| { let rel = rel_str(&r.root, p); let (ch, _, _, m) = text_metrics(&read_text(p)); format!(r#"{{"id":"{}","path":"{}","chars":{ch},"est_minutes":{m}}}"#, json_escape(&slug_id(&rel)), json_escape(&rel)) }).collect::<Vec<_>>()) }
fn budget_json(r: &Repo) -> String {
    let (mut tot, mut warn, mut items) = (0.0, 0usize, Vec::new());
    for p in r.manuscripts() {
        let rel = rel_str(&r.root, &p); let (ch, cjk, _, m) = text_metrics(&read_text(&p)); tot += m;
        let st = if ch > 0 && m <= 90.0 { "PASS" } else { warn += 1; "WARN" };
        items.push(format!(r#"{{"id":"{}","path":"{}","cjk_chars":{cjk},"est_minutes":{m},"status":"{st}"}}"#, json_escape(&slug_id(&rel)), json_escape(&rel)));
    }
    format!(r#"{{"status":"{}","total_minutes":{tot:.1},"items":{}}}"#, if warn == 0 && !items.is_empty() { "PASS" } else { "WARN" }, arr(&items))
}
fn sources_json(r: &Repo) -> String {
    let s = parse_sources(&r.root); let ver = s.iter().filter(|x| x.2.starts_with("verified")).count(); let unv = s.len().saturating_sub(ver);
    let items: Vec<_> = s.iter().take(20).map(|(i, t, st)| format!(r#"{{"id":"{}","title":"{}","status":"{}"}}"#, json_escape(i), json_escape(t), json_escape(st))).collect();
    format!(r#"{{"status":"{}","total":{},"verified":{ver},"unverified":{unv},"items":{}}}"#, if unv == 0 && !s.is_empty() { "PASS" } else { "WARN" }, s.len(), arr(&items))
}
fn quality_json(r: &Repo) -> String {
    let (mut sum, mut items) = (0usize, Vec::new());
    for p in r.manuscripts() {
        let t = read_text(&p); let h = t.lines().filter(|l| l.starts_with('#')).count();
        let c = ["来源", "sources.yaml", "http", "引"].iter().filter(|k| t.contains(**k)).count();
        let sc = (40 + h.min(10) * 3 + c * 5 + if t.chars().count() >= 500 { 10 } else { 0 }).min(100); sum += sc;
        items.push(format!(r#"{{"path":"{}","headings":{h},"citations":{c},"score":{sc}}}"#, json_escape(&rel_str(&r.root, &p))));
    }
    format!(r#"{{"avg_score":{},"items":{}}}"#, if items.is_empty() { 0 } else { sum / items.len() }, arr(&items))
}
fn find_ms(r: &Repo, id: &str) -> Option<std::path::PathBuf> {
    let ms = r.manuscripts(); if id.is_empty() { return ms.into_iter().next(); }
    ms.into_iter().find(|p| { let rel = rel_str(&r.root, p); slug_id(&rel) == id || rel == id || p.file_stem().and_then(|s| s.to_str()) == Some(id) })
}
fn tsv_list(p: &std::path::Path, k: [&str; 3], wrap: &str) -> String {
    let items: Vec<_> = read_tsv(p).iter().enumerate().map(|(i, row)| format!(r#"{{"id":{},{:?}:"{}",{:?}:"{}",{:?}:"{}"}}"#, i + 1, k[0], json_escape(col(row, 0)), k[1], json_escape(col(row, 1)), k[2], json_escape(col(row, 2)))).collect();
    format!(r#"{{"count":{},{wrap:?}:{}}}"#, items.len(), arr(&items))
}
fn render_html(r: &Repo, q: &str, mode: &str) -> String {
    let (title, body) = find_ms(r, &query_param(q, "id").unwrap_or_default()).map(|p| (rel_str(&r.root, &p), read_text(&p))).unwrap_or(("Empty".into(), "No manuscript.".into()));
    let css = if mode == "Presenter" {
        "body{margin:0;padding:28px 32px;background:#0f172a;color:#e2e8f0;font:16px/1.75 system-ui,-apple-system,sans-serif;max-width:860px;margin-inline:auto}h1{font-size:24px;color:#f8fafc;border-bottom:2px solid #38bdf8;padding-bottom:10px;margin:0 0 18px}h2{font-size:19px;color:#38bdf8;margin:22px 0 8px}h3{font-size:16px;color:#93c5fd;margin:16px 0 6px}p{margin:8px 0;color:#cbd5e1}blockquote{margin:12px 0;padding:8px 14px;border-left:3px solid #38bdf8;background:#1e293b;color:#f1f5f9;border-radius:0 6px 6px 0}.meta{font-size:12px;color:#94a3b8;text-transform:uppercase;letter-spacing:.06em;margin-bottom:6px}"
    } else {
        "body{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1.2rem;line-height:1.75;color:#0f172a;background:#fff}h1{border-bottom:2px solid #0284c7;padding-bottom:8px}h2{color:#0369a1;margin-top:1.5rem}blockquote{border-left:3px solid #0284c7;padding-left:12px;color:#334155;margin:12px 0}.meta{font-size:12px;color:#64748b;text-transform:uppercase}"
    };
    let mut h = format!("<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\"><title>{} - {mode}</title><style>{css}</style></head><body><div class=\"meta\">{mode} View</div><h1>{}</h1>", html_escape(&title), html_escape(&title));
    for l in body.lines().map(str::trim_end) {
        if let Some(x) = l.strip_prefix("### ") { h.push_str(&format!("<h3>{}</h3>", html_escape(x))); }
        else if let Some(x) = l.strip_prefix("## ") { h.push_str(&format!("<h3>{}</h3>", html_escape(x))); }
        else if let Some(x) = l.strip_prefix("# ") { h.push_str(&format!("<h2>{}</h2>", html_escape(x))); }
        else if let Some(x) = l.strip_prefix("> ") { h.push_str(&format!("<blockquote>{}</blockquote>", html_escape(x))); }
        else if !l.trim().is_empty() { h.push_str(&format!("<p>{}</p>", html_escape(l))); }
    }
    h + "</body></html>"
}
pub fn dispatch_api(repo: &Repo, method: &str, path: &str, query: &str, body: &str) -> (u16, &'static str, String) {
    match (method, path) {
        ("GET", "/api/health") => (200, JSON, r#"{"status":"ok","engine":"rust-std","version":"2.0.0-rust"}"#.into()),
        ("GET", "/api/overview") => (200, JSON, overview_json(repo)),
        ("GET", "/api/roles") => { let items: Vec<_> = repo.roles().iter().map(|p| { let t = read_text(p); let ti = t.lines().find(|l| l.starts_with('#')).unwrap_or("Role").trim_start_matches('#').trim(); format!(r#"{{"path":"{}","title":"{}","lines":{}}}"#, json_escape(&rel_str(&repo.root, p)), json_escape(ti), t.lines().count()) }).collect(); (200, JSON, format!(r#"{{"count":{},"items":{}}}"#, items.len(), arr(&items))) }
        ("GET", "/api/manuscripts") => (200, JSON, format!(r#"{{"items":{}}}"#, manuscripts_json(repo))),
        ("GET", "/api/manuscripts/compare") => {
            let ms = repo.manuscripts();
            let a = query_param(query, "a").and_then(|i| find_ms(repo, &i)).or_else(|| ms.first().cloned());
            let b = query_param(query, "b").and_then(|i| find_ms(repo, &i)).or_else(|| ms.get(1).cloned());
            match (a, b) {
                (Some(pa), Some(pb)) => { let (ta, tb) = (read_text(&pa), read_text(&pb)); let (sa, sb): (HashSet<&str>, HashSet<&str>) = (ta.lines().collect(), tb.lines().collect()); let c = sa.intersection(&sb).count();
                    (200, JSON, format!(r#"{{"a":"{}","b":"{}","lines_a":{},"lines_b":{},"common":{c},"only_a":{},"only_b":{}}}"#, json_escape(&rel_str(&repo.root, &pa)), json_escape(&rel_str(&repo.root, &pb)), sa.len(), sb.len(), sa.len() - c, sb.len() - c)) }
                _ => (404, JSON, r#"{"error":"need_two_manuscripts"}"#.into()),
            }
        }
        ("GET", p) if p.starts_with("/api/manuscripts/") => { let id = url_decode(&p[17..]); match find_ms(repo, &id) {
            Some(fp) => { let t = read_text(&fp); let (ch, _, _, m) = text_metrics(&t); (200, JSON, format!(r#"{{"id":"{}","path":"{}","chars":{ch},"lines":{},"est_minutes":{m},"content":"{}"}}"#, json_escape(&id), json_escape(&rel_str(&repo.root, &fp)), t.lines().count(), json_escape(&t))) }
            None => (404, JSON, r#"{"error":"manuscript_not_found"}"#.into()),
        } }
        ("GET", "/api/audit/budget") => (200, JSON, budget_json(repo)),
        ("GET", "/api/audit/sources") => (200, JSON, sources_json(repo)),
        ("GET", "/api/audit/quality") => (200, JSON, quality_json(repo)),
        ("POST", "/api/audit/run") => (200, JSON, format!(r#"{{"budget":{},"sources":{},"quality":{}}}"#, budget_json(repo), sources_json(repo), quality_json(repo))),
        ("GET", "/api/verify-all") => {
            let (rc, mc, sc, bok) = (repo.roles().len(), repo.manuscripts().len(), parse_sources(&repo.root).len(), budget_json(repo).starts_with(r#"{"status":"PASS""#));
            let ov = if rc > 0 && mc > 0 && sc > 0 && bok { "PASS" } else { "WARN" };
            (200, JSON, format!(r#"{{"overall":"{ov}","checks":[{{"name":"roles","ok":{},"count":{rc}}},{{"name":"manuscripts","ok":{},"count":{mc}}},{{"name":"sources","ok":{},"count":{sc}}},{{"name":"budget","ok":{bok}}}]}}"#, rc > 0, mc > 0, sc > 0))
        }
        ("GET", "/api/stories") => (200, JSON, tsv_list(&repo.tsv("rust_stories.tsv"), ["title", "tag", "content"], "items")),
        ("POST", "/api/stories") => { let (t, g, c) = (json_str_field(body, "title").unwrap_or("Untitled".into()), json_str_field(body, "tag").unwrap_or("general".into()), json_str_field(body, "content").or_else(|| json_str_field(body, "text")).unwrap_or_default()); let ok = append_tsv(&repo.tsv("rust_stories.tsv"), &[&t, &g, &c]); (if ok { 201 } else { 500 }, JSON, format!(r#"{{"saved":{ok},"title":"{}"}}"#, json_escape(&t))) }
        ("GET", "/api/rehearsal") | ("GET", "/api/rehearsal/logs") => (200, JSON, tsv_list(&repo.tsv("rust_rehearsal.tsv"), ["session", "minutes", "notes"], "logs")),
        ("POST", "/api/rehearsal/logs") => { let (s, m, n) = (json_str_field(body, "session").unwrap_or("rehearsal".into()), json_str_field(body, "minutes").unwrap_or("30".into()), json_str_field(body, "notes").unwrap_or_default()); let ok = append_tsv(&repo.tsv("rust_rehearsal.tsv"), &[&s, &m, &n]); (if ok { 201 } else { 500 }, JSON, format!(r#"{{"saved":{ok},"session":"{}"}}"#, json_escape(&s))) }
        ("GET", "/api/rehearsal/certificate") => { let rows = read_tsv(&repo.tsv("rust_rehearsal.tsv")); let mins: f64 = rows.iter().filter_map(|r| col(r, 1).parse::<f64>().ok()).sum(); (200, JSON, format!(r#"{{"ready":{},"sessions":{},"total_minutes":{mins:.1},"verdict":"{}"}}"#, !rows.is_empty(), rows.len(), if !rows.is_empty() { "READY" } else { "NEEDS_REHEARSAL" })) }
        ("GET", "/api/projects") => { let items: Vec<_> = walk_ext(&repo.root.join("projects"), "json").into_iter().chain(repo.manuscripts()).map(|p| format!("\"{}\"", json_escape(&rel_str(&repo.root, &p)))).collect(); (200, JSON, format!(r#"{{"count":{},"items":{}}}"#, items.len(), arr(&items))) }
        ("POST", "/api/projects/generate") => { let (t, m) = (json_str_field(body, "topic").or_else(|| json_str_field(body, "title")).unwrap_or("AI Lecture".into()), json_str_field(body, "minutes").unwrap_or("60".into())); (200, JSON, format!(r#"{{"title":"{}","minutes":"{}","sections":["1. Hook & Problem","2. Core Evidence & Cases","3. Live Demo & Practice","4. Takeaways & Q&A"]}}"#, json_escape(&t), json_escape(&m))) }
        ("POST", "/api/tools/estimate-time") => { let (ch, cjk, w, m) = text_metrics(&json_str_field(body, "text").unwrap_or_default()); (200, JSON, format!(r#"{{"chars":{ch},"cjk_chars":{cjk},"words":{w},"est_minutes":{m}}}"#)) }
        ("POST", "/api/tools/lint-text") => {
            let txt = json_str_field(body, "text").unwrap_or_default();
            let mut iss: Vec<String> = txt.split(|c| "。！？!?\n".contains(c)).filter(|s| s.chars().count() > 80).map(|s| format!(r#"{{"kind":"long_sentence","len":{},"sample":"{}"}}"#, s.chars().count(), json_escape(&s.chars().take(24).collect::<String>()))).collect();
            for (k, ws) in [("filler", ["其实", "然后", "就是说"]), ("stiffness", ["被", "进行", "综上所述"])] { for w in ws { let c = txt.matches(w).count(); if c > 0 { iss.push(format!(r#"{{"kind":"{k}","word":"{w}","count":{c}}}"#)); } } }
            (200, JSON, format!(r#"{{"score":{},"issues":{}}}"#, 100usize.saturating_sub(iss.len() * 10), arr(&iss)))
        }
        ("GET", "/api/corpus/search") => {
            let q = query_param(query, "q").unwrap_or_default(); let ql = q.to_lowercase(); let mut hits = Vec::new();
            if !ql.is_empty() { 'o: for p in repo.manuscripts().into_iter().chain(repo.roles()) { for (i, l) in read_text(&p).lines().enumerate() {
                if l.to_lowercase().contains(&ql) { hits.push(format!(r#"{{"path":"{}","line":{},"snippet":"{}"}}"#, json_escape(&rel_str(&repo.root, &p)), i + 1, json_escape(&l.chars().take(120).collect::<String>()))); if hits.len() >= 30 { break 'o; } }
            } } }
            (200, JSON, format!(r#"{{"query":"{}","count":{},"matches":{}}}"#, json_escape(&q), hits.len(), arr(&hits)))
        }
        ("GET", "/api/export/bundle") => (200, JSON, format!(r#"{{"overview":{},"manuscripts":{},"sources":{}}}"#, overview_json(repo), manuscripts_json(repo), sources_json(repo))),
        ("GET", "/api/export/presenter-html") => (200, HTML, render_html(repo, query, "Presenter")),
        ("GET", "/api/export/handout-html") => (200, HTML, render_html(repo, query, "Handout")),
        _ => (404, "application/json", r#"{"error":"not_found"}"#.into()),
    }
}
pub fn run_cli_cmd(repo: &Repo, cmd: &str, args: &[String]) -> Result<String, String> {
    match cmd {
        "audit" => Ok(dispatch_api(repo, "POST", "/api/audit/run", "", "").2),
        "verify" => Ok(dispatch_api(repo, "GET", "/api/verify-all", "", "").2),
        "overview" => Ok(dispatch_api(repo, "GET", "/api/overview", "", "").2),
        "export" => Ok(dispatch_api(repo, "GET", match args.first().map(String::as_str) { Some("presenter") => "/api/export/presenter-html", Some("handout") => "/api/export/handout-html", _ => "/api/export/bundle" }, "", "").2),
        "doctor" => Ok(format!(r#"{{"ok":{},"roles_dir":{},"projects_dir":{},"sources_yaml":{},"outputs_dir":{}}}"#, repo.root.join("sources.yaml").is_file(), repo.root.join("roles").is_dir(), repo.root.join("projects").is_dir(), repo.root.join("sources.yaml").is_file(), repo.root.join("outputs").is_dir())),
        _ => Err(format!("unknown command: {cmd}")),
    }
}
