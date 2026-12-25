use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
pub struct Repo { pub root: PathBuf }
impl Repo {
    pub fn new(root: PathBuf) -> Self { Self { root } }
    pub fn roles(&self) -> Vec<PathBuf> { walk_ext(&self.root.join("roles"), "md") }
    pub fn manuscripts(&self) -> Vec<PathBuf> { let mut v = walk_ext(&self.root.join("projects"), "md"); v.extend(walk_ext(&self.root.join("outputs"), "md")); v }
    pub fn tsv(&self, name: &str) -> PathBuf { self.root.join("outputs").join(name) }
}
pub fn read_text(p: &Path) -> String { fs::read_to_string(p).unwrap_or_default() }
pub fn rel_str(root: &Path, p: &Path) -> String { p.strip_prefix(root).unwrap_or(p).to_string_lossy().replace('\\', "/") }
pub fn slug_id(rel: &str) -> String { rel.trim_end_matches(".md").replace(['/', ' '], "_") }
pub fn html_escape(s: &str) -> String { s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;") }
pub fn walk_ext(dir: &Path, ext: &str) -> Vec<PathBuf> {
    fn rec(d: &Path, ext: &str, out: &mut Vec<PathBuf>) { if let Ok(rd) = fs::read_dir(d) { for p in rd.flatten().map(|e| e.path()) {
        if p.is_dir() { rec(&p, ext, out); } else if p.extension().and_then(|s| s.to_str()) == Some(ext) { out.push(p); }
    } } }
    let mut out = Vec::new(); rec(dir, ext, &mut out); out.sort(); out
}
pub fn json_escape(s: &str) -> String {
    let mut o = String::with_capacity(s.len());
    for c in s.chars() { match c { '\\' => o.push_str("\\\\"), '"' => o.push_str("\\\""), '\n' => o.push_str("\\n"), '\r' => o.push_str("\\r"), '\t' => o.push_str("\\t"),
        c if (c as u32) < 0x20 => o.push_str(&format!("\\u{:04x}", c as u32)), c => o.push(c) } }
    o
}
fn read_hex4(ch: &mut std::str::Chars) -> Option<u16> {
    let mut p = ch.clone();
    let mut v = 0u16;
    for _ in 0..4 { v = (v << 4) | p.next()?.to_digit(16)? as u16; }
    *ch = p;
    Some(v)
}
pub fn json_str_field(body: &str, key: &str) -> Option<String> {
    let (pat, mut rest) = (format!("\"{key}\""), body);
    while let Some(i) = rest.find(&pat) {
        if let Some(a) = rest[i + pat.len()..].trim_start().strip_prefix(':').and_then(|s| s.trim_start().strip_prefix('"')) {
            let (mut ch, mut val) = (a.chars(), String::new());
            while let Some(c) = ch.next() {
                if c == '\\' {
                    match ch.next() {
                        Some('n') => val.push('\n'), Some('r') => val.push('\r'), Some('t') => val.push('\t'),
                        Some('b') => val.push('\u{0008}'), Some('f') => val.push('\u{000C}'),
                        Some('u') => if let Some(hi) = read_hex4(&mut ch) {
                            if (0xD800..=0xDBFF).contains(&hi) {
                                let mut p = ch.clone();
                                if p.next() == Some('\\') && p.next() == Some('u') {
                                    if let Some(lo) = read_hex4(&mut p).filter(|x| (0xDC00..=0xDFFF).contains(x)) {
                                        ch = p;
                                        let cp = 0x10000 + (((hi as u32 - 0xD800) << 10) | (lo as u32 - 0xDC00));
                                        val.push(char::from_u32(cp).unwrap_or('\u{FFFD}'));
                                        continue;
                                    }
                                }
                                val.push('\u{FFFD}');
                            } else { val.push(char::from_u32(hi as u32).unwrap_or('\u{FFFD}')); }
                        },
                        Some(x) => val.push(x), None => break,
                    }
                } else if c == '"' { return Some(val); } else { val.push(c); }
            }
        }
        rest = &rest[i + pat.len()..];
    }
    None
}
pub fn url_decode(s: &str) -> String {
    let (b, mut out, mut i) = (s.as_bytes(), Vec::with_capacity(s.len()), 0);
    while i < b.len() {
        if b[i] == b'%' && i + 2 < b.len() { if let Ok(v) = u8::from_str_radix(&s[i + 1..i + 3], 16) { out.push(v); i += 3; continue; } }
        out.push(if b[i] == b'+' { b' ' } else { b[i] }); i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}
pub fn query_param(q: &str, key: &str) -> Option<String> { q.split('&').filter_map(|p| p.split_once('=')).find(|(k, _)| *k == key).map(|(_, v)| url_decode(v)) }
pub fn text_metrics(s: &str) -> (usize, usize, usize, f64) {
    let (ch, cjk, w) = (s.chars().filter(|c| !c.is_whitespace()).count(), s.chars().filter(|&c| c >= '\u{2E80}').count(), s.split_whitespace().filter(|w| w.is_ascii()).count());
    let u = if cjk > 0 { cjk + w } else { w.max(ch / 5) }; (ch, cjk, w, ((u as f64 / 220.0) * 10.0).round() / 10.0)
}
pub fn parse_sources(root: &Path) -> Vec<(String, String, String)> {
    let (mut out, mut id, mut t, mut st) = (Vec::new(), String::new(), String::new(), String::new());
    for l in read_text(&root.join("sources.yaml")).lines().map(str::trim) {
        if l.starts_with("\"id\":") { if !id.is_empty() { out.push((std::mem::take(&mut id), std::mem::take(&mut t), std::mem::take(&mut st))); } id = json_str_field(l, "id").unwrap_or_default(); }
        else if l.starts_with("\"title\":") && t.is_empty() { t = json_str_field(l, "title").unwrap_or_default(); }
        else if l.starts_with("\"status\":") && st.is_empty() { st = json_str_field(l, "status").unwrap_or_default(); }
    }
    if !id.is_empty() { out.push((id, t, st)); } out
}
pub fn read_tsv(p: &Path) -> Vec<Vec<String>> { read_text(p).lines().filter(|l| !l.trim().is_empty()).map(|l| l.split('\t').map(String::from).collect()).collect() }
pub fn append_tsv(p: &Path, cols: &[&str]) -> bool {
    if let Some(d) = p.parent() { let _ = fs::create_dir_all(d); }
    let line = cols.iter().map(|c| c.replace(['\t', '\r', '\n'], " ")).collect::<Vec<_>>().join("\t");
    OpenOptions::new().create(true).append(true).open(p).and_then(|mut f| writeln!(f, "{line}")).is_ok()
}
