"""Bound local browser replays, including sites whose own JS loops on mousemove."""
import subprocess,sys,os,signal,json
from pathlib import Path
def run(mode,workspace,name,out,seconds=42):
    here=Path(__file__).resolve()
    out=Path(out)
    proc=subprocess.Popen([sys.executable,'-B',str(here),mode,str(workspace),name,str(out)],start_new_session=True)
    try:code=proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGTERM)
        proc.wait(timeout=8)
        p=out/'partial.json'
        if not p.exists():raise RuntimeError('timeout before browser evidence')
        record=json.loads(p.read_text())
        record['errors'].append('action timeout, incomplete')
        record['timed_out']=True
        (out/'states.json').write_text(json.dumps(record,ensure_ascii=False,allow_nan=False))
        return
    if code:raise RuntimeError('browser subtask failed')
if __name__=='__main__':
    import prepare, motion,compat,controls
    mod={'motion':motion,'clips':compat,'control':controls}[sys.argv[1]]
    mod.capture(Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))

