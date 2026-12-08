// node app/test_lang.js: checks the Spanish text the screen builds from pieces
const assert = require('assert');
const {tr} = require('./static/lang.js');
assert.equal(tr('Shopping list'), 'Lista de compras');
assert.equal(tr('\n      Our recipes\n'), '\n      Nuestras recetas\n');
assert.equal(tr('partly cloudy\n24°/15° · 30% rain'), 'parcialmente nublado\n24°/15° · 30% lluvia');
assert.equal(tr('Work · usually 20 min · +6 traffic'), 'Work · normalmente 20 min · +6 de tráfico');
assert.equal(tr('Fed at 7:12am by Sam'), 'Comieron a las 7:12am, por Sam');
assert.equal(tr('Wet food · 7:12am by Alex'), 'Comida húmeda · 7:12am, por Alex');
assert.equal(tr('Size of a hamster'), 'Del tamaño de un hámster');
assert.equal(tr('22 weeks and 1 day'), '22 semanas y 1 día');
assert.equal(tr('Rice, Step 3 — done!'), 'Rice, Step 3: ¡listo!');
assert.equal(tr('Chicken & Quinoa Bowl'), 'Chicken & Quinoa Bowl');  // recipe titles stay as written
console.log('ok');
