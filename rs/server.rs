use std::io::{self, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::{sync::Arc, thread, time::Duration};

const MAX_HEADER: usize = 64 * 1024;
const MAX_BODY: usize = 16 * 1024 * 1024;

pub fn serve(repo: Arc<crate::domain::Repo>, host: &str, port: u16) -> io::Result<()> {
    let listener = TcpListener::bind((host, port))?;
    println!("Report Paper Rust Studio listening on http://{host}:{port}");
    for stream in listener.incoming().flatten() {
        let repo = Arc::clone(&repo);
        thread::spawn(move || { let _ = handle(stream, &repo); });
    }
    Ok(())
}

fn handle(mut s: TcpStream, repo: &crate::domain::Repo) -> io::Result<()> {
    let t = Some(Duration::from_secs(10));
    let _ = s.set_read_timeout(t);
    let _ = s.set_write_timeout(t);
    let (mut buf, mut tmp) = (Vec::with_capacity(4096), [0u8; 4096]);
    let head_end = loop {
        if let Some(p) = buf.windows(4).position(|w| w == b"\r\n\r\n") { break p; }
        if buf.len() >= MAX_HEADER {
            return write_resp(&mut s, 431, "application/json", br#"{"error":"headers_too_large"}"#, false);
        }
        let n = s.read(&mut tmp)?;
        if n == 0 { return Ok(()); }
        buf.extend_from_slice(&tmp[..n]);
    };
    let head = String::from_utf8_lossy(&buf[..head_end]);
    let mut lines = head.split("\r\n");
    let mut parts = lines.next().unwrap_or("").split_whitespace();
    let (method, target) = match (parts.next(), parts.next()) {
        (Some(m), Some(t)) => (m, t),
        _ => return write_resp(&mut s, 400, "application/json", br#"{"error":"bad_request"}"#, false),
    };
    let clen: usize = lines
        .filter_map(|l| l.split_once(':'))
        .find(|(k, _)| k.trim().eq_ignore_ascii_case("content-length"))
        .and_then(|(_, v)| v.trim().parse().ok())
        .unwrap_or(0);
    if clen > MAX_BODY {
        return write_resp(&mut s, 413, "application/json", br#"{"error":"payload_too_large"}"#, false);
    }
    let mut body_bytes = buf[head_end + 4..].to_vec();
    while body_bytes.len() < clen {
        let want = (clen - body_bytes.len()).min(tmp.len());
        let n = s.read(&mut tmp[..want])?;
        if n == 0 { break; }
        body_bytes.extend_from_slice(&tmp[..n]);
    }
    body_bytes.truncate(clen);
    if method == "OPTIONS" {
        return write_resp(&mut s, 204, "text/plain", b"", true);
    }
    let (path, query) = target.split_once('?').unwrap_or((target, ""));
    let body = String::from_utf8_lossy(&body_bytes);
    match (method, path) {
        ("GET", "/" | "/index.html") => write_resp(&mut s, 200, "text/html; charset=utf-8", crate::ui::INDEX_HTML.as_bytes(), false),
        (_, p) if p.starts_with("/api/") || p == "/api" => {
            let (st, ct, out) = crate::engine::dispatch_api(repo, method, p, query, &body);
            write_resp(&mut s, st, ct, out.as_bytes(), false)
        }
        _ => write_resp(&mut s, 404, "application/json", br#"{"error":"not_found"}"#, false),
    }
}

fn write_resp(s: &mut TcpStream, code: u16, ct: &str, body: &[u8], pre: bool) -> io::Result<()> {
    let reason = match code {
        200 => "OK", 201 => "Created", 204 => "No Content", 400 => "Bad Request", 404 => "Not Found",
        405 => "Method Not Allowed", 409 => "Conflict", 413 => "Payload Too Large", 431 => "Headers Too Large", _ => "Error",
    };
    let cors = if pre { "Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS\r\nAccess-Control-Allow-Headers: Content-Type\r\n" } else { "" };
    let hdr = format!("HTTP/1.1 {code} {reason}\r\nContent-Type: {ct}\r\nContent-Length: {}\r\nAccess-Control-Allow-Origin: *\r\n{cors}Connection: close\r\n\r\n", body.len());
    s.write_all(hdr.as_bytes())?;
    if !body.is_empty() { s.write_all(body)?; }
    s.flush()
}
