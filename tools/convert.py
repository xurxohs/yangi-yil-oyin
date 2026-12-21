"""Собирает автономный index.html из артборда холста Apple.dc.html.

Шаблон холста ({{дыры}}, <sc-for>, <sc-if>) переводится в htm-разметку для Preact;
логика компонента переносится как есть. Preact и htm встраиваются в страницу,
поэтому экран работает без сети (кроме шрифта Inter, у которого есть системный запасной).
"""
import re
import sys

SRC, OUT, PREACT, HTM = sys.argv[1:5]
src = open(SRC, encoding='utf-8').read()

style = src.split('<style>', 1)[1].split('</style>', 1)[0].strip()
markup = src.split('</helmet>', 1)[1].split('</x-dc>', 1)[0].strip()
script = src.split('data-props=', 1)[1].split("'>", 1)[1].split('</script>', 1)[0]

# ---------- шаблон -> htm ----------
TOKEN = re.compile(
    r'(?P<forOpen><sc-for\s[^>]*>)|(?P<forClose></sc-for>)|(?P<ifOpen><sc-if\s[^>]*>)|(?P<ifClose></sc-if>)'
    r'|(?P<attr>[\w:-]+)="\{\{\s*(?P<attrPath>[^}]+?)\s*\}\}"'
    r'|\{\{\s*(?P<hole>[^}]+?)\s*\}\}'
)
scope = []  # стек: ('for', переменная) | ('if', None)


def resolve(path):
    path = path.strip()
    head = path.split('.')[0]
    loop_vars = {v for kind, v in scope if kind == 'for'}
    return path if head in loop_vars else 'v.' + path


def attr_hole(tag, name):
    m = re.search(name + r'="\{\{\s*([^}]+?)\s*\}\}"', tag)
    if not m:
        raise ValueError('no ' + name + ' in ' + tag)
    return m.group(1)


out = []
pos = 0
for m in TOKEN.finditer(markup):
    text = markup[pos:m.start()]
    assert '`' not in text and '${' not in text, 'static text would break the template'
    out.append(text)
    pos = m.end()
    if m.group('forOpen'):
        tag = m.group('forOpen')
        lst = resolve(attr_hole(tag, 'list'))
        var = re.search(r'as="(\w+)"', tag).group(1)
        out.append('${(' + lst + ').map((' + var + ') => html`')
        scope.append(('for', var))
    elif m.group('forClose'):
        assert scope.pop()[0] == 'for'
        out.append('`)}')
    elif m.group('ifOpen'):
        cond = resolve(attr_hole(m.group('ifOpen'), 'value'))
        out.append('${' + cond + ' ? html`')
        scope.append(('if', None))
    elif m.group('ifClose'):
        assert scope.pop()[0] == 'if'
        out.append('` : null}')
    elif m.group('attr'):
        out.append(m.group('attr') + '=${' + resolve(m.group('attrPath')) + '}')
    else:
        out.append('${' + resolve(m.group('hole')) + '}')
out.append(markup[pos:])
assert not scope, 'unbalanced sc-for / sc-if'
template = ''.join(out)

# ---------- логика ----------
script = script.replace('class Component extends DCLogic {', 'class App extends Component {', 1)
script = script.replace("const FONT = 'Inter, system-ui, sans-serif';",
                        "const FONT = 'Inter, -apple-system, BlinkMacSystemFont, system-ui, sans-serif';", 1)
assert 'class App extends Component' in script

style = style.replace('body{margin:0;background:#000}', '')

page = f'''<!doctype html>
<html lang="uz">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Yangi yil oʻyini — efir ekrani</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,100..900&display=swap">
<style>
html,body{{margin:0;height:100%;background:#000;overflow:hidden}}
#viewport{{position:fixed;inset:0;display:flex;align-items:center;justify-content:center}}
#stage{{width:1920px;height:1080px;flex:none;transform-origin:center center}}
{style}
</style>
</head>
<body>
<div id="viewport"><div id="stage"></div></div>
<!-- Preact (MIT) и htm (Apache-2.0) встроены, чтобы экран работал без сети -->
<script>{open(PREACT, encoding='utf-8').read().strip()}</script>
<script>{open(HTM, encoding='utf-8').read().strip()}</script>
<script>
'use strict';
const {{ h, render, Component }} = preact;
const html = htm.bind(h);

// Настройки. Их можно менять в адресе: ?reveal=0.8&finale=1.5&pool=40000&demo=0
const query = new URLSearchParams(location.search);
const CONFIG = {{
  revealSeconds: Number(query.get('reveal')) || 1.1, // пауза между остановками барабанов, сек
  poolSize: Number(query.get('pool')) || 48213,       // сколько билетов участвует
  finaleSpeed: Number(query.get('finale')) || 1,      // скорость финальной анимации
  finaleDemo: query.get('demo') !== '0'                // добирать финал до 30 демо-победителей
}};
{script}
App.prototype.render = function () {{
  const v = this.renderVals();
  return html`{template}`;
}};

// Горячие клавиши оператора
function toggleFullscreen() {{
  if (document.fullscreenElement) document.exitFullscreen();
  else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen();
}}
function handleKey(app, e) {{
  if (e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key;
  const onButton = e.target && e.target.tagName === 'BUTTON';
  if (k === 'f' || k === 'F') {{ toggleFullscreen(); return; }}
  if (app.state.phase === 'finale') {{
    if (k === 'Escape') app.closeFinale();
    if (k === 'r' || k === 'R') app.startFinale();
    return;
  }}
  const v = app.renderVals();
  if ((k === ' ' || k === 'Enter') && !onButton) {{
    e.preventDefault();
    if (v.isWon) v.primaryAction(); else if (v.canStart) app.start();
  }} else if (k === 'ArrowLeft') app.step(-1);
  else if (k === 'ArrowRight') app.step(1);
  else if (k === 'u' || k === 'U') app.undo();
  else if (k === 'y' || k === 'Y') app.openFinale();
  else if (/^[1-5]$/.test(k)) app.pick(PRIZES[Number(k) - 1].id);
}}
const baseMount = App.prototype.componentDidMount;
const baseUnmount = App.prototype.componentWillUnmount;
App.prototype.componentDidMount = function () {{
  baseMount.call(this);
  this.onKey = (e) => handleKey(this, e);
  window.addEventListener('keydown', this.onKey);
}};
App.prototype.componentWillUnmount = function () {{
  window.removeEventListener('keydown', this.onKey);
  baseUnmount.call(this);
}};

// Сцена 1920×1080 вписывается в любой экран без искажений
const stage = document.getElementById('stage');
function fit() {{ stage.style.transform = 'scale(' + Math.min(innerWidth / 1920, innerHeight / 1080) + ')'; }}
addEventListener('resize', fit);
fit();
render(html`<${{App}} ...${{CONFIG}} />`, stage);
</script>
</body>
</html>
'''
open(OUT, 'w', encoding='utf-8').write(page)
print('written', OUT, len(page), 'bytes; template holes converted')
