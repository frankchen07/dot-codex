"""Catch common destructive shell commands before execution. No shell evaluation."""
import json
import os
import shlex
import sys


def risky(args):
    while args and (args[0] in ('sudo', 'env', 'command', 'exec', 'builtin', 'time', '!', 'then', 'do', 'if') or '=' in args[0]):
        args = args[1:]
    if not args:
        return False
    name = os.path.basename(args[0])
    rest = args[1:]
    if name in ('bash', 'zsh', 'sh', 'dash'):
        return any(blocked(rest[i+1]) for i, a in enumerate(rest[:-1]) if a.startswith('-') and 'c' in a)
    if name == 'git':
        while rest and rest[0].startswith('-'):
            rest = rest[2:] if rest[0] in ('-C', '-c', '--git-dir', '--work-tree', '--namespace') else rest[1:]
        return bool(rest) and (rest[0] in ('push','clean','restore')
            or '--hard' in rest or rest[:2] in (['stash','drop'],['stash','clear'])
            or rest[0] == 'checkout' and any(x in rest for x in ('--','.', '-f','--force')))
    if name == 'gh':
        return (rest[:2] in (['pr','merge'],['repo','delete'])
            or rest[:2] == ['repo','edit'] and any(a.startswith('--visibility') for a in rest)
            or 'api' in rest and any('merge' in a.lower() or 'DELETE' in a.upper() for a in rest))
    if name in ('npm','pnpm','yarn','bun') and 'publish' in rest:
        return True
    if name in ('vercel','npx','pnpm','bunx') and 'vercel' in args + [name]:
        return '--prod' in rest or '--target=production' in rest or 'production' in rest
    if name == 'rm':
        flags = ''.join(a[1:] for a in rest if a.startswith('-') and not a.startswith('--'))
        return ('f' in flags or '--force' in rest) and ('r' in flags.lower() or '--recursive' in rest)
    return False


def blocked(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|()\n')
    lexer.whitespace = ' \t\r'
    lexer.commenters = ''
    args = []
    for token in lexer:
        if token and set(token) <= set(';&|()\n'):
            if risky(args):
                return True
            args = []
        else:
            args.append(token)
    return risky(args)


try:
    if blocked(json.load(sys.stdin)['tool_input']['command']):
        print('Blocked by personal command policy. Leave this operation to the user.', file=sys.stderr)
        sys.exit(2)
except (ValueError, KeyError, TypeError):
    print('Blocked because the command could not be parsed. Simplify it.', file=sys.stderr)
    sys.exit(2)
