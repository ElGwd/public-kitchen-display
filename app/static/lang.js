// English/Spanish switch for the screen and phone pages, kept per device like the theme. The pages are written in English;
// in Spanish this swaps known text, including text scripts add later, for its translation. Recipes, news and names stay as written.
let lang = 'en';
try { if (localStorage.getItem('lang') === 'es') lang = 'es'; } catch (e) {}
const LOCALE = lang === 'es' ? 'es' : [];  // for toLocaleDateString

function toggleLang() {
  try { localStorage.setItem('lang', lang === 'es' ? 'en' : 'es'); } catch (e) {}
  location.reload();  // the pages hold English, so a reload is the simple way back
}

const ES = {
  // screen
  'Our recipes': 'Nuestras recetas', 'Shopping list': 'Lista de compras', 'Timer': 'Temporizador', 'Timers': 'Temporizadores',
  'Scan or tap the sticker to send a link': 'Escanea o toca la etiqueta para enviar un enlace',
  'Tap anywhere to close': 'Toca en cualquier lugar para cerrar', 'Theme: Auto': 'Tema: auto', '⚙ Settings': '⚙ Ajustes', 'Theme: Light': 'Tema: claro',
  'Theme: Dark': 'Tema: oscuro', 'Weather': 'El tiempo', 'Tomorrow': 'Mañana', 'No crashes or hold-ups on the way.': 'Sin choques ni retrasos en el camino.',
  'major': 'grave', 'Cats fed': 'Los gatos ya comieron', 'Feed cats': 'Dar de comer a los gatos', 'tap when fed': 'toca cuando hayan comido',
  'tap when done': 'toca cuando esté hecho', 'Daily': 'Diario', 'Clean litter': 'Limpiar el arenero', 'Bins out tonight': 'Sacar la basura esta noche',
  'Recycling': 'Reciclaje', 'Green': 'Verde', 'due today': 'para hoy', 'overdue since yesterday': 'atrasada desde ayer', 'overdue': 'atrasada',
  'long weekend': 'fin de semana largo', 'Shops may keep holiday hours': 'Las tiendas pueden tener horario de feriado',
  'Most shops closed': 'La mayoría de las tiendas cierran', 'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
  'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo', 'Slow traffic': 'Tráfico lento',
  'Roadworks': 'Obras', 'Road closed': 'Calle cortada', 'road closed': 'calle cortada', 'Accident': 'Accidente', 'accident': 'accidente',
  'Incident': 'Incidente', 'major delay': 'gran retraso', 'Public holiday': 'Feriado', 'Today': 'Hoy', 'Any day now!': '¡En cualquier momento!',
  'Sizes are a rough guide': 'Los tamaños son aproximados', 'Dismiss': 'Apagar', 'Nothing on the list': 'No hay nada en la lista',
  'Clear ticked items': 'Borrar lo marcado', 'Could not clear the list.': 'No se pudo borrar la lista.', 'Full screen': 'Pantalla completa',
  '✕ Close': '✕ Cerrar', 'Home': 'Inicio', 'No recipe cards yet.': 'Todavía no hay recetas.',
  'Ingredients': 'Ingredientes', 'Method': 'Preparación', '‹ Back': '‹ Atrás', 'Next ›': 'Siguiente ›', 'Original page': 'Página original',
  'Save as card': 'Guardar como receta', 'Saved ✓': 'Guardada ✓', 'Already saved': 'Ya está guardada', 'Couldn’t save': 'No se pudo guardar',
  'How to': 'Cómo se usa', 'Contents': 'Contenido', '↑ Contents': '↑ Contenido', 'Open': 'Abrir',
  'Guide to the kitchen screen and this page': 'Guía de la pantalla de la cocina y de esta página', 'All done': 'Todo listo', 'All': 'Todo',
  'Cancel timer': 'Cancelar temporizador', 'Close live news': 'Cerrar las noticias en vivo', 'News': 'Noticias',
  'Settings': 'Ajustes', 'Home, people, pets, kids, news and bins': 'Casa, personas, mascotas, niños, noticias y basura', 'Save': 'Guardar',
  'Settings saved.': 'Ajustes guardados.', '📌 New note': '📌 Nota nueva', 'Calendar': 'Calendario', 'All shops': 'Todas las tiendas', 'Shop': 'Tienda', 'Section': 'Sección', '🔈 Move sound to Bluetooth': '🔈 Pasar el sonido al Bluetooth', '🔊 Back to the screen': '🔊 Volver a la pantalla', 'new product': 'producto nuevo', 'All shops': 'Todas las tiendas', 'Sound on screen': 'Sonido en la pantalla', 'Sound on Mac': 'Sonido en la Mac', 'Sound on the Mac speakers.': 'Sonido en los parlantes de la Mac.', 'Sound on the screen.': 'Sonido en la pantalla.', "The Mac speakers aren't connected.": 'Los parlantes de la Mac no están conectados.', 'Birthdays': 'Cumpleaños', '(no title)': '(sin título)', 'Baby due': 'Fecha prevista del bebé', 'All day': 'Todo el día', 'Nothing on': 'Nada',
  'No calendars yet. Add a Local Calendar for each person in Home Assistant.': 'Todavía no hay calendarios. Agrega un Local Calendar para cada persona en Home Assistant.', 'Tap to add it to the list': 'Toca para agregarla a la lista', 'Set up this kitchen': 'Configura esta cocina',
  'Scan the QR code with a phone, then tap Settings': 'Escanea el código QR con un teléfono y toca Ajustes',
  'People': 'Personas', 'Pets': 'Mascotas', 'Babies and kids': 'Bebés y niños', 'Bins': 'Basura', 'Search': 'Buscar', 'Clear': 'Borrar',
  'Remove': 'Quitar', 'Not set': 'Sin configurar', 'Name': 'Nombre', 'Picture': 'Imagen', 'From': 'Desde', 'Date': 'Fecha', 'Kind': 'Tipo',
  'Country': 'País', 'Searching…': 'Buscando…', 'News source': 'Fuente de noticias', 'Other…': 'Otra…', 'No news': 'Sin noticias',
  'Bin night': 'Noche de la basura', 'Tile shows from': 'La tarjeta aparece desde', 'Drive time to': 'Tiempo en coche a',
  '+ Add a person': '+ Agregar una persona', '+ Add a pet': '+ Agregar una mascota', '+ Add a job': '+ Agregar una tarea',
  '+ Add a baby or kid': '+ Agregar un bebé o niño', 'Note stickers': 'Etiquetas de notas', '+ Add a note sticker': '+ Agregar una etiqueta de nota',
  "This tag isn't set up in the kitchen's Settings.": 'Esta etiqueta no está configurada en los Ajustes de la cocina.', 'Save to get its sticker address.': 'Guarda para ver la dirección de su etiqueta.', 'On the way: due date': 'En camino: fecha prevista', 'Born: birthday': 'Nacido: cumpleaños',
  'New person': 'Persona nueva', 'Nobody yet': 'Nadie todavía', 'None': 'Ninguno', 'No jobs yet': 'Sin tareas', 'New pet': 'Mascota nueva', 'New job': 'Tarea nueva',
  'Baby on the way': 'Bebé en camino', 'A kid': 'Un niño', 'New kid': 'Niño nuevo', 'No date yet': 'Sin fecha', 'New note sticker': 'Etiqueta nueva', 'Not saved yet': 'Sin guardar',
  // phone
  'Kitchen': 'Cocina', 'Send to the kitchen screen': 'Enviar a la pantalla de la cocina',
  'Paste a link (recipe, YouTube, anything)': 'Pega un enlace (receta, YouTube, lo que sea)', 'Show on screen': 'Mostrar en pantalla',
  'Back to dashboard': 'Volver al inicio', 'Video on the screen': 'Video en la pantalla', 'Quieter': 'Bajar', 'Play / pause': 'Reproducir / pausa',
  'Louder': 'Subir', 'Notes': 'Notas', 'Due by the end of today, shows on the kitchen screen until done':
  'Para hoy, se muestra en la pantalla hasta que esté hecha', 'e.g. Hang the clothes': 'p. ej. Tender la ropa', 'Add': 'Agregar', 'Done': 'Hecho',
  'Cats': 'Gatos', 'Wet food': 'Comida húmeda', 'Dry food': 'Comida seca', 'Litter': 'Arenero', 'Mark fed': 'Ya comieron',
  'Mark cleaned': 'Ya está limpio',
  'Update kitchen': 'Actualizar la cocina', 'Get the latest version from GitHub': 'Descargar la última versión de GitHub', 'Update': 'Actualizar',
  'They ring on the kitchen screen': 'Suenan en la pantalla de la cocina', 'Quick start': 'Inicio rápido', 'Custom timer': 'Temporizador personalizado',
  'Timer name': 'Nombre', 'e.g. Rice': 'p. ej. Arroz', 'Minutes': 'Minutos', 'Start timer': 'Iniciar', 'Add items': 'Agregar artículos',
  'milk, eggs…': 'leche, huevos…', 'Recipes': 'Recetas', 'Tap one to cook it on the kitchen screen': 'Toca una para cocinarla en la pantalla',
  'Recently sent': 'Enviado hace poco', 'Show': 'Mostrar', 'Cook': 'Cocinar', 'List': 'Lista', 'Sections': 'Secciones',
  'Language': 'Idioma', 'English or Spanish, on this device': 'Inglés o español, en este dispositivo',
  'Menu': 'Menú', 'Close': 'Cerrar', 'English or Spanish, on this phone': 'Inglés o español, en este teléfono', 'Sound': 'Sonido',
  'Comes from the kitchen screen': 'Sale de la pantalla de la cocina', 'Comes from the Mac speakers': 'Sale de los parlantes del Mac',
  'Use the Mac': 'Usar el Mac', 'Use the screen': 'Usar la pantalla', 'Guide to the kitchen screen and this page': 'Guía de la pantalla y de esta página',
  'Home, people, pets, kids, news and bins': 'Casa, personas, mascotas, niños, noticias y basura',
  'On the kitchen screen': 'En la pantalla de la cocina', 'On screen': 'En pantalla', 'On screen · video': 'En pantalla · video',
  'On screen · recipe': 'En pantalla · receta', 'Play or pause': 'Reproducir o pausar', 'Back to the dashboard': 'Volver al inicio',
  'Close the video': 'Cerrar el video', 'Which list': 'Qué lista', 'Shopping': 'Compras', 'Wish list': 'Lista de deseos',
  'Add milk, eggs…': 'Agrega leche, huevos…', 'Buy again': 'Volver a comprar', 'Matching products': 'Productos que coinciden',
  'Link to show on the kitchen screen': 'Enlace para mostrar en la pantalla', 'Paste a recipe or YouTube link': 'Pega una receta o un enlace de YouTube',
  'Save it to the wish list instead': 'Guardarlo en la lista de deseos', 'Add a note for today': 'Agrega una nota para hoy',
  'New note, shows on the kitchen screen until done': 'Nota nueva, se muestra en la pantalla hasta que esté hecha',
  'Search our recipes': 'Buscar en nuestras recetas', 'Photo': 'Foto', 'Show only': 'Mostrar solo', 'Sent lately': 'Enviado hace poco',
  'No recipe has that name.': 'Ninguna receta tiene ese nombre.', 'Running timers': 'Temporizadores en marcha',
  'Start one · rings on the kitchen screen': 'Inicia uno · suena en la pantalla de la cocina', 'Timer name (optional)': 'Nombre (opcional)',
  'Name it (optional), e.g. Rice': 'Ponle nombre (opcional), p. ej. Arroz', 'Other minutes': 'Otros minutos', 'Other: minutes': 'Otro: minutos',
  'Start': 'Iniciar', '+1 min': '+1 min', 'That timer has finished.': 'Ese temporizador ya terminó.',
  'Couldn’t reach the kitchen. Try again.': 'No se pudo conectar con la cocina. Vuelve a intentarlo.',
  // server messages
  "Only a master phone can do that.": 'Solo un teléfono principal puede hacer eso.',
  'No link found — copy a link starting with http and try again.': 'No hay enlace: copia uno que empiece con http y vuelve a intentarlo.',
  "That link goes to a device in the house, so it can't be shown.": 'Ese enlace va a un aparato de la casa, así que no se puede mostrar.',
  'Playing in the corner of the screen ✓': 'Reproduciendo en la esquina de la pantalla ✓',
  "The screen isn't ready yet. Give it a minute after switching on.": 'La pantalla aún no está lista. Espera un minuto después de encenderla.',
  'Recipe sent — showing the clean view ✓': 'Receta enviada, en vista limpia ✓', "The screen isn't ready yet.": 'La pantalla aún no está lista.',
  'Screen is back on the dashboard.': 'La pantalla volvió al inicio.', 'Sent to the kitchen screen ✓': 'Enviado a la pantalla de la cocina ✓',
  'Unknown media button.': 'Botón desconocido.', 'Nothing is playing on the screen.': 'No se está reproduciendo nada en la pantalla.',
  "Couldn't start the update. Run kitchen update on the Pi.": 'No se pudo actualizar. Ejecuta kitchen update en la Pi.',
  'Updating — the screen reloads in about a minute.': 'Actualizando: la pantalla se recarga en un minuto más o menos.',
  'How many minutes?': '¿Cuántos minutos?', 'Timers can be up to 12 hours.': 'Los temporizadores pueden durar hasta 12 horas.',
  'Video closed.': 'Video cerrado.', 'Timer cancelled.': 'Temporizador cancelado.', 'Alarm dismissed.': 'Alarma apagada.',
  'Type something to add.': 'Escribe algo para agregar.', 'Added to the list.': 'Agregado a la lista.', 'Updated.': 'Actualizado.',
  'Ticked items cleared.': 'Se borró lo marcado.', 'Unknown job.': 'Tarea desconocida.', 'Walked': 'Paseado', 'Birthday today!': '¡Cumpleaños hoy!', 'Birthday tomorrow': 'Cumpleaños mañana', 'Write a note first.': 'Primero escribe una nota.',
  'Note added to the kitchen screen.': 'Nota agregada a la pantalla.', 'Note cleared.': 'Nota borrada.',
  // weather, shop aisles, recipe groups
  'clear': 'despejado', 'mostly clear': 'casi despejado', 'partly cloudy': 'parcialmente nublado', 'overcast': 'nublado', 'fog': 'niebla',
  'drizzle': 'llovizna', 'rain': 'lluvia', 'heavy rain': 'lluvia fuerte', 'showers': 'chubascos', 'heavy showers': 'chubascos fuertes',
  'storms': 'tormentas', 'Fruit & veg': 'Frutas y verduras', 'Bakery': 'Panadería', 'Meat & fish': 'Carne y pescado',
  'Dairy & eggs': 'Lácteos y huevos', 'Pantry': 'Despensa', 'Frozen': 'Congelados', 'Drinks': 'Bebidas', 'Household': 'Hogar',
  'Pets': 'Mascotas', 'Other': 'Otros', 'Chicken': 'Pollo', 'Beef': 'Carne de res', 'Pork': 'Cerdo', 'Lamb': 'Cordero', 'Fish': 'Pescado',
  'Salmon': 'Salmón', 'Prawn': 'Camarones', 'Rice': 'Arroz', 'Noodles': 'Fideos', 'Potato': 'Papa', 'Bread': 'Pan',
  // baby
  'A little fat is forming under the skin, and soft cartilage is turning into bone.': 'Se forma un poco de grasa bajo la piel, y el cartílago blando se convierte en hueso.',
  'Ears are in place, so baby may start to hear your voice.': 'Las orejas ya están en su lugar, así que el bebé puede empezar a oír tu voz.',
  'A waxy coating called vernix is forming to protect the skin.': 'Se forma una capa cerosa llamada vérnix que protege la piel.',
  'Halfway there! Kicks may start to feel stronger.': '¡A mitad de camino! Las patadas pueden sentirse más fuertes.',
  'Baby swallows a little fluid, practising for digestion.': 'El bebé traga un poco de líquido para practicar la digestión.',
  'Eyebrows and eyelids have formed.': 'Ya se formaron las cejas y los párpados.',
  'Baby can feel movement, like you walking or dancing.': 'El bebé siente el movimiento, como cuando caminas o bailas.',
  'The lungs are growing the branches they will breathe with.': 'Los pulmones desarrollan las ramas con las que va a respirar.',
  'Hair is growing and getting its colour.': 'El pelo crece y toma su color.', 'The eyes are starting to open.': 'Los ojos empiezan a abrirse.',
  'Baby now has regular times for sleeping and waking.': 'El bebé ya tiene horarios para dormir y despertar.',
  'Baby can blink, and may even dream.': 'El bebé puede parpadear, y hasta soñar.', 'Bones are hardening.': 'Los huesos se están endureciendo.',
  'Baby is putting on fat to keep warm after birth.': 'El bebé acumula grasa para estar abrigado al nacer.',
  'Baby can turn their head from side to side.': 'El bebé puede girar la cabeza de lado a lado.',
  'Fingernails and toenails have grown in.': 'Ya crecieron las uñas de las manos y los pies.',
  'The skull stays soft to make birth easier.': 'El cráneo sigue blando para facilitar el parto.', 'The lungs are nearly ready.': 'Los pulmones están casi listos.',
  'Most of the growing now is putting on weight.': 'Ahora casi todo el crecimiento es ganar peso.',
  'Baby may drop lower, getting ready for birth.': 'El bebé puede bajar, preparándose para nacer.',
  'Baby is practising breathing and sucking.': 'El bebé practica respirar y succionar.', 'Everything is ready for life outside.': 'Todo está listo para la vida afuera.',
  'Full term: any day now.': 'A término: en cualquier momento.', 'Due this week!': '¡Nace esta semana!',
};
const ANIMALS = {'a baby chick': 'un pollito', 'a hamster': 'un hámster', 'a chipmunk': 'una ardilla listada', 'a hedgehog': 'un erizo', 'a baby otter': 'una nutria bebé',
  'a parrot': 'un loro', 'a squirrel': 'una ardilla', 'a bunny': 'un conejito', 'an owl': 'un búho', 'a kitten': 'un gatito', 'a skunk': 'un zorrillo',
  'a rabbit': 'un conejo', 'a duck': 'un pato', 'a chicken': 'una gallina', 'a cat': 'un gato', 'a monkey': 'un mono', 'a raccoon': 'un mapache',
  'a fox': 'un zorro', 'a koala': 'un koala', 'a penguin': 'un pingüino', 'a small dog': 'un perrito', 'a lamb': 'un corderito',
  'a baby goat': 'un cabrito', 'a joey': 'una cría de canguro'};
const days = n => n + (n === '1' ? ' día' : ' días');
const ES_RE = [
  [/^usually (\d+) min$/, 'normalmente $1 min'], [/^Usually (\d+) min at this time$/, 'Normalmente $1 min a esta hora'],
  [/^traffic adds (\d+) min$/, 'el tráfico suma $1 min'], [/^\+(\d+) traffic$/, '+$1 de tráfico'], [/^(\d+)% rain$/, '$1% lluvia'],
  [/^(\d+) left$/, 'faltan $1'], [/^(.+) turns (\d+)$/, '$1 cumple $2'], [/^Turning (\d+)$/, 'Cumple $1'], [/^(.+) due$/, '$1: fecha prevista'], [/^From (\S+)$/, 'Desde $1'], [/^Phone: (.+)$/, 'Teléfono: $1'], [/^Drive to (.+)$/, 'En coche a $1'], [/^Born (.+)$/, 'Nació el $1'], [/^Added by (.+)$/, 'Agregada por $1'], [/^\+(\d+) more$/, '+$1 más'], [/^(\d+) of (\d+)$/, '$1 de $2'], [/^Birthday in (\d+) days$/, 'Cumpleaños en $1 días'], [/^(\d+) weeks$/, '$1 semanas'], [/^(\d+) weeks and (\d+) days?$/, (_, w, d) => `${w} semanas y ${days(d)}`],
  [/^Size of (.+)$/, (_, a) => 'Del tamaño de ' + (ANIMALS[a] || a)], [/^About ([\d.]+) cm long and (.+)$/, 'Mide unos $1 cm y pesa $2'],
  [/^Due (\d+[ap]m)$/, 'Toca a las $1'], [/^Due (.+)$/, 'Fecha prevista: $1'], [/^(\d+) days to go$/, (_, d) => 'faltan ' + days(d)],
  [/^overdue (\d+) days$/, (_, d) => 'atrasada ' + days(d)], [/^Not done for (\d+) days$/, (_, d) => 'Sin hacer hace ' + days(d)],
  [/^(Fed|Cleaned) at (\S+)(?: by (.+))?$/, (_, v, t, who) => `${v} a las ${t}${who ? ', por ' + who : ''}`], [/^(\d+:\d\d[ap]m) by (.+)$/, '$1, por $2'], [/^Start (\S+) min timer$/, 'Iniciar temporizador de $1 min'],
  [/^Step (\d+)$/, 'Paso $1'], [/^[Ss]erves (\d+)$/, 'Para $1'], [/^Timer started: (.+)$/, 'Temporizador iniciado: $1'],
  [/^(.+) — done!$/, '$1: ¡listo!'], [/^Back to (.+)$/, 'Volver a $1'], [/^(.+) marked as (fed|cleaned)\.$/, '$1: listo.'],
  [/^(.+) is already on the kitchen screen\.$/, '$1 ya está en la pantalla.'],
  [/^Notes · (\d+)$/, 'Notas · $1'], [/^All · (\d+)$/, 'Todas · $1'], [/^(\d+) of (\d+) done$/, '$1 de $2 hechas'],
  [/^(.+): one more minute$/, '$1: un minuto más'], [/^Cancel (.+)$/, 'Cancelar $1'], [/^Edit (.+)$/, 'Editar $1'],
];

// One phrase, or phrases joined by " · " or new lines, as the screen builds its tiles
function tr(text) {
  return text.split(/( · |\n)/).map(part => {
    const s = part.trim();
    if (!s || s === '·') return part;
    let out = ES[s] ?? (s === 'Fed' ? 'Comieron' : s === 'Cleaned' ? 'Limpio' : null);
    if (out === null) {
      const rule = ES_RE.find(([re]) => re.test(s));
      if (!rule) return part;
      out = s.replace(rule[0], rule[1]).replace(/^Fed /, 'Comieron ').replace(/^Cleaned /, 'Limpiado ');
    }
    return part.replace(s, out);
  }).join('');
}

// Free text (notes, headlines: marked data-mt) goes to the Pi's /api/translate, which asks DeepL
const mtCache = new Map(), mtWaiting = new Set();
let mtTimer = null;
function machine(node) {
  const s = node.nodeValue.trim();
  if (!s) return;
  const t = mtCache.get(s);
  if (t === undefined) { mtWaiting.add(s); clearTimeout(mtTimer); mtTimer = setTimeout(fetchMachine, 300); }
  else if (t !== s) node.nodeValue = node.nodeValue.replace(s, t);
}
async function fetchMachine() {
  const texts = [...mtWaiting].slice(0, 20);
  texts.forEach(s => mtWaiting.delete(s));
  let got = false;
  try {
    const out = (await (await fetch('/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                      body: JSON.stringify({texts})})).json()).texts;
    texts.forEach((s, i) => {
      if (out[i] == null) return;  // Google didn't answer: asked again when the text next shows
      mtCache.set(s, out[i]); mtCache.set(out[i], out[i]); got = true;
    });
  } catch (e) {}
  if (mtWaiting.size) fetchMachine();
  if (got) translate(document.body);
}

function translate(root) {
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    if (n.parentNode.closest('script, style, textarea')) continue;
    const t = tr(n.nodeValue);
    if (t !== n.nodeValue) n.nodeValue = t;  // an unchanged value doesn't fire the observer again
    else if (n.parentNode.closest('[data-mt]')) machine(n);
  }
  for (const el of (root.querySelectorAll ? root.querySelectorAll('[placeholder], [aria-label], [alt]') : [])) {
    for (const a of ['placeholder', 'aria-label', 'alt']) if (el.hasAttribute(a)) el.setAttribute(a, tr(el.getAttribute(a)));
  }
}

if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded', () => {
  const btn = document.getElementById('lang-btn');  // names the language it switches to
  if (btn) btn.textContent = lang === 'es' ? 'English' : 'Español';
});
if (typeof document !== 'undefined' && lang === 'es') {
  document.documentElement.lang = 'es';
  document.documentElement.setAttribute('translate', 'no');  // stops Chrome offering to translate it back
  document.head.insertAdjacentHTML('beforeend', '<meta name="google" content="notranslate">');
  document.addEventListener('DOMContentLoaded', () => {
    translate(document.body);
    document.title = tr(document.title);
    new MutationObserver(list => list.forEach(m => translate(m.type === 'characterData' ? m.target.parentNode : m.target)))
      .observe(document.body, {childList: true, characterData: true, subtree: true});
  });
}
if (typeof module !== 'undefined') module.exports = {tr};
