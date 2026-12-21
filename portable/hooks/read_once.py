"""Advisory for repeated simple cat commands. Never read or retain file contents."""
import hashlib, json, os, re, shlex, sys, time
from pathlib import Path

def main(event):
    session = event.get('session_id')
    if not session or os.getenv('READ_ONCE_DISABLED') == '1':
        return
    digest = lambda s: hashlib.sha256(s.encode()).hexdigest()
    root = Path.home()/'.codex'/'read-once'
    state = root/(digest(session)+'.json')
    if event['hook_event_name'] == 'PostCompact':
        state.unlink(missing_ok=True)
        return
    command = event.get('tool_input', {}).get('command','')
    args = shlex.split(command)
    if len(args)!=2 or args[0] != 'cat' or not re.fullmatch(r'[a-zA-Z0-9_./ +@-]+',args[1]) or args[1].startswith('-'):
        return
    path = (Path(event['cwd'])/args[1]).resolve()
    if not path.is_file():
        return
    st = path.stat()
    key = digest(str(path)+':'+str(st.st_mtime_ns)+':'+str(st.st_size))
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    now = time.time()
    ttl = int(os.getenv('READ_ONCE_TTL','1200'))
    old = json.loads(state.read_text()) if state.exists() else {}
    entries = {k:v for k,v in old.items() if now-v<ttl}
    if key in entries:
        print(json.dumps({'hookSpecificOutput':{'hookEventName':'PreToolUse','additionalContext':'This same file was recently requested unchanged. Reuse prior output if complete.'}}))
    entries[key] = now
    tmp = state.with_suffix('.%d.tmp'%os.getpid())
    with tmp.open('x') as f:
        json.dump(entries,f)
    tmp.replace(state)

if __name__ == '__main__':
    os.umask(0o077)
    try:
        main(json.load(sys.stdin))
    except (KeyError,ValueError,TypeError,OSError,AttributeError):
        pass
