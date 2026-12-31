#!/usr/bin/env python3
"""Serve the Cut & Code app locally: python3 app/server.py [port]"""
import http.server, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
port = int(sys.argv[1]) if len(sys.argv) > 1 else 5173
print(f"Cut & Code app on http://localhost:{port}")
http.server.ThreadingHTTPServer(("127.0.0.1", port), http.server.SimpleHTTPRequestHandler).serve_forever()
