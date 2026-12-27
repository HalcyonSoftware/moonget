use std::env;
use std::path::PathBuf;
use std::process::{Command, ExitCode};

const BANNER: &str = "moonget 1.0 Beta - GitHub Release\n\nMade by FedotovDev and nightOS contributors.\n\nLicensed with Mozilla Public License 2.0\n\nthanks for using moonget ^w^";


fn backend_path() -> Option<PathBuf> {
    let candidates = [
        PathBuf::from("/usr/lib/moonget/moonget_backend.py"),
        PathBuf::from("/usr/local/lib/moonget/moonget_backend.py"),
        PathBuf::from("/usr/share/moonget/moonget_backend.py"),
    ];

    for path in candidates {
        if path.is_file() {
            return Some(path);
        }
    }

    None
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        println!("{BANNER}");
        return ExitCode::SUCCESS;
    }
    let backend = match backend_path() {
        Some(p) => p,
        None => {
            eprintln!("moonget: Python backend not found. Set MOONGET_BACKEND to moonget_backend.py.");
            return ExitCode::FAILURE;
        }
    };
    let status = Command::new("python3")
        .arg(backend)
        .args(args)
        .status();
    match status {
        Ok(s) => ExitCode::from(s.code().unwrap_or(1).clamp(0, 255) as u8),
        Err(e) => {
            eprintln!("moonget: cannot start Python backend: {e}");
            ExitCode::FAILURE
        }
    }
}
