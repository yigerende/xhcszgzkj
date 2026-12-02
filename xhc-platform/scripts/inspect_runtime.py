from pathlib import Path
import sys
sys.stdout.reconfigure(encoding='utf-8')
root=Path(__file__).resolve().parents[1]
for name in sys.argv[1:] or ['server','portal','admin']:
 p=root/'.local'/(name+'.log')
 if p.exists():print(name,p.read_text(encoding='utf-8',errors='replace')[-16000:])
