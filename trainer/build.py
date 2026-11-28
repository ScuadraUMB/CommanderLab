s = open('shell.html').read()
for tag, f in [('DATA', 'data.js'), ('ENGINE', 'engine.js'), ('HUMAN', 'human.js'), ('TEXT', 'cardtext.js'),
               ('CLCORE', ['core.js', 'yawgmoth.js']), ('CLDECKS', 'cl_decks.js'), ('CLHUMAN', 'cl_human.js'), ('CLUI', 'cl_ui.js'), ('UI', 'ui.js')]:
    src = '\n'.join(open(x).read() for x in (f if isinstance(f, list) else [f]))
    s = s.replace(f'/*{tag}*/', src.replace('</script', '<\\/script'))
open('index.html', 'w').write(s)
print(len(s))
