s = open('shell.html').read()
for tag, f in [('DATA', 'data.js'), ('ENGINE', 'engine.js'), ('HUMAN', 'human.js'), ('TEXT', 'cardtext.js'), ('UI', 'ui.js')]:
    s = s.replace(f'/*{tag}*/', open(f).read().replace('</script', '<\\/script'))
open('index.html', 'w').write(s)
print(len(s))
