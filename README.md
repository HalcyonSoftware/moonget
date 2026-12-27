# moonget 1.0 Beta

A small Linux package-manager prototype with three parts:

- **Rust** — terminal frontend (`rust/`)
- **Python** — package-management backend (`python/`, standard library only)
- **Go** — optional repository HTTP server (`go-server/`)

The repository index is a JSON file and can be hosted on any static HTTP(S) host. The Go server is optional.

## Requirements

- Linux
- Python 3.9+
- Rust toolchain (`cargo`) to build the frontend
- Go 1.20+ only if you want to run the optional repository server

## Build and run from this directory

```sh
cargo build --release --manifest-path rust/Cargo.toml
MOONGET_BACKEND="$PWD/python/moonget_backend.py" ./rust/target/release/moonget help
```

For convenience during development, create an alias:

```sh
alias moonget='MOONGET_BACKEND="$HOME/path/to/moonget/python/moonget_backend.py" /path/to/moonget/rust/target/release/moonget'
```

The Rust executable delegates commands to the Python backend. For a system installation, install the Python file to `/usr/local/lib/moonget/moonget_backend.py` and the Rust executable to `/usr/local/bin/moonget`, or set `MOONGET_BACKEND` to its installed path.

## Commands

```text
moonget
moonget install PACKAGE
moonget repo update
moonget repo add SERVER_URL
moonget remove PACKAGE
moonget update PACKAGE
moonget update
moonget ver
moonget ver update
moonget dev
moonget help
```

## Repository format

See [`examples/repo.json`](examples/repo.json). Example:

```json
{
  "name": "My repository",
  "packages": {
    "my-app": {
      "version": "1.2.0",
      "type": "file",
      "url": "https://host.example/my-app",
      "filename": "my-app",
      "size": 123456,
      "sha256": "64-character-lowercase-sha256"
    }
  }
}
```

Supported `type` values:

- `file` — download one file into the package's own directory.
- `zip` — download and safely extract a ZIP archive.
- `tar` — download and safely extract a tar archive (`.tar`, `.tar.gz`, `.tar.xz`, etc.).

`size` is the expected download size in bytes and is used for the free-space check. `sha256` is required; moonget refuses to install a package if the checksum is missing or incorrect. The checksum protects the downloaded package from accidental corruption or changes in transit, but it does **not** prove that the publisher is trustworthy. Repository indexes are not signed in this beta.

Package URLs can point to any HTTP(S) host; they do not need to share a domain with the JSON repository.

## Run the optional Go repository server

Put `repo.json` in a directory named `repository/` and package files under `repository/packages/`.

```sh
go run ./go-server -listen 127.0.0.1:8080 -root ./repository
```

The index is then available at `http://127.0.0.1:8080/repo.json`; files are served under `/packages/`. For public use, put it behind HTTPS and a reverse proxy. Static hosting works too.

## Data locations

- Package files: `~/.local/share/moonget/packages/`
- Download cache: `~/.local/share/moonget/cache/`
- Installed-package database: `~/.local/share/moonget/installed.json`
- Repository configuration: `~/.config/moonget/repos.json`

Set `MOONGET_OFFICIAL_REPO` before first launch to configure the official repository URL. The default is a placeholder URL and should be replaced for a real release.

## Beta limitations

- `moonget ver update` is deliberately not an automatic binary updater yet. It prints that self-update is not configured; safely replacing the running executable needs a signed release manifest and platform-specific release artifacts.
- This prototype downloads files into moonget-managed package directories. It does not run install scripts, register desktop entries, add binaries to `PATH`, or resolve dependencies.
- `repo update` refreshes repository indexes; it does not install or upgrade packages.
- Package removal only deletes the package's own managed directory.
- Third-party repositories are untrusted. Review package metadata and publishers before installing. Do not run unknown downloaded programs.

## License

Mozilla Public License 2.0. Add the full MPL-2.0 license text to the release repository before publishing.
