mod domain;
mod engine;
mod server;
mod ui;

use std::{env, path::PathBuf, process, sync::Arc, time::Instant};

const USAGE: &str = "Usage: report-paper [--root <dir>] <command> [args]\n\
  serve [--host 127.0.0.1] [--port 8765] | audit | verify | doctor | export | overview | bench [N] | -h";

fn main() {
    let raw: Vec<String> = env::args().skip(1).collect();
    let (mut root, mut args, mut i) = (String::from("."), Vec::new(), 0);
    while i < raw.len() {
        if raw[i] == "--root" && i + 1 < raw.len() {
            root = raw[i + 1].clone();
            i += 2;
        } else {
            args.push(raw[i].clone());
            i += 1;
        }
    }
    if args.is_empty() || matches!(args[0].as_str(), "-h" | "--help" | "help") {
        println!("{USAGE}");
        return;
    }
    let repo = Arc::new(domain::Repo::new(PathBuf::from(&root)));
    let (cmd, rest) = (args[0].as_str(), &args[1..]);
    match cmd {
        "serve" => {
            let (mut host, mut port, mut j) = (String::from("127.0.0.1"), 8765u16, 0);
            while j < rest.len() {
                match (rest[j].as_str(), rest.get(j + 1)) {
                    ("--host", Some(h)) => { host = h.clone(); j += 2; }
                    ("--port", Some(p)) => { port = p.parse().unwrap_or(8765); j += 2; }
                    _ => j += 1,
                }
            }
            if let Err(e) = server::serve(repo, &host, port) { eprintln!("server error: {e}"); process::exit(1); }
        }
        "audit" | "verify" | "doctor" | "export" | "overview" => match engine::run_cli_cmd(&repo, cmd, rest) {
            Ok(out) => if !out.is_empty() { println!("{out}"); },
            Err(e) => { eprintln!("{e}"); process::exit(1); }
        },
        "bench" => {
            let n: usize = rest.first().and_then(|s| s.parse().ok()).unwrap_or(1000).max(1);
            let paths = ["/api/health", "/api/overview", "/api/audit/budget", "/api/audit/sources", "/api/verify-all"];
            let t0 = Instant::now();
            for k in 0..n { let _ = engine::dispatch_api(&repo, "GET", paths[k % paths.len()], "", ""); }
            let ms = t0.elapsed().as_secs_f64() * 1000.0;
            println!("bench: {n} calls in {ms:.2} ms ({:.0} req/s)", (n as f64) / (ms / 1000.0).max(1e-9));
        }
        _ => { eprintln!("unknown command: {cmd}\n{USAGE}"); process::exit(2); }
    }
}
