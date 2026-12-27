// moonget repository server. Static hosting is also supported; this server is optional.
package main

import (
	"flag"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
)

func main() {
	addr := flag.String("listen", "127.0.0.1:8080", "listen address")
	root := flag.String("root", "./repository", "repository root directory")
	flag.Parse()

	absRoot, err := filepath.Abs(*root)
	if err != nil {
		log.Fatal(err)
	}
	if err := os.MkdirAll(filepath.Join(absRoot, "packages"), 0755); err != nil {
		log.Fatal(err)
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/repo.json", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		http.ServeFile(w, r, filepath.Join(absRoot, "repo.json"))
	})
	mux.Handle("/packages/", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
			return
		}
		clean := filepath.Clean(strings.TrimPrefix(r.URL.Path, "/packages/"))
		if clean == "." || strings.HasPrefix(clean, "..") || filepath.IsAbs(clean) {
			http.NotFound(w, r)
			return
		}
		target := filepath.Join(absRoot, "packages", clean)
		rel, err := filepath.Rel(filepath.Join(absRoot, "packages"), target)
		if err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("X-Content-Type-Options", "nosniff")
		http.ServeFile(w, r, target)
	}))
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		http.Error(w, "moonget repository server: use /repo.json or /packages/...", http.StatusNotFound)
	})

	log.Printf("moonget repository server listening on http://%s", *addr)
	log.Printf("repository directory: %s", absRoot)
	log.Fatal(http.ListenAndServe(*addr, mux))
}
