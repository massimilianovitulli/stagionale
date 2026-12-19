"""One-off: why some Valle d'Aosta pages are skipped."""
import subprocess, sys, io, re, urllib.request
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pypdf']); from pypdf import PdfReader
b = urllib.request.urlopen(urllib.request.Request('https://cf.regione.vda.it/allegati/bollettini/dettaglio/temperature_Zona_B.pdf', headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
for i, pg in enumerate(PdfReader(io.BytesIO(b)).pages[1:6]):
    t = pg.extract_text() or ''; print('=== pagina', i + 1, repr(t[:900]))
