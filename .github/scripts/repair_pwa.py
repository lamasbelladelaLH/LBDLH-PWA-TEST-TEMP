#!/usr/bin/env python3
"""Apply narrowly scoped persistence rollback fixes to the demo Dependiente PWA."""
from pathlib import Path
import re
import subprocess
import sys
import os

root = Path(sys.argv[1] if len(sys.argv) > 1 else 'site')
html = root / 'Dependiente' / 'index.html'
if not html.is_file():
    raise SystemExit(f'No se encontró {html}')
s = html.read_text(encoding='utf-8')

def replace_once(old: str, new: str, label: str):
    global s
    count = s.count(old)
    if count != 1:
        raise SystemExit(f'Patch detenido: {label}: se esperaba 1 coincidencia y hay {count}.')
    s = s.replace(old, new, 1)

replace_once(
    'function applyOpening(d,filename){\n  let ps=d.products',
    'function applyOpening(d,filename){\n  let previousState=JSON.parse(JSON.stringify(state));\n  let ps=d.products',
    'snapshot previo de apertura')
replace_once(
    "  document.getElementById('openingInfo').innerHTML='<p class=\"usd\">Apertura cargada: '+state.products.length+' productos</p>';\n  persist();renderAll();\n}",
    "  if(!persist()){\n    // No presentar la apertura como cargada si el almacenamiento rechazó el guardado.\n    state=previousState;\n    renderAll();\n    return;\n  }\n  document.getElementById('openingInfo').innerHTML='<p class=\"usd\">Apertura cargada: '+state.products.length+' productos</p>';\n  renderAll();\n}",
    'rollback de apertura')

replacements = [
("function add(id){if(state.isClosed)return alert('Este cierre ya fue exportado. Importa una nueva apertura para continuar.');let p=state.products.find(x=>x.id===id);if(!p||p.qty<=0)return;let l=state.cart.find(x=>x.productId===id);if(l)l.qty++;else state.cart.push({productId:id,sourceProductId:p.sourceId,code:p.code,name:p.name,qty:1,priceCUP:p.priceCUP,priceUSD:p.priceUSD,costUnit:p.costUnit,costKnown:p.costKnown});renderCart();persist()}",
 "function add(id){if(state.isClosed)return alert('Este cierre ya fue exportado. Importa una nueva apertura para continuar.');let p=state.products.find(x=>x.id===id);if(!p||p.qty<=0)return;let previous=JSON.parse(JSON.stringify(state)),l=state.cart.find(x=>x.productId===id);if(l)l.qty++;else state.cart.push({productId:id,sourceProductId:p.sourceId,code:p.code,name:p.name,qty:1,priceCUP:p.priceCUP,priceUSD:p.priceUSD,costUnit:p.costUnit,costKnown:p.costKnown});if(!persist()){state=previous;renderCart();return;}renderCart()}"),
("function qty(i,v){if(state.isClosed)return;state.cart[i].qty=Math.max(1,num(v));renderCart();persist()}",
 "function qty(i,v){if(state.isClosed)return;let previous=JSON.parse(JSON.stringify(state));state.cart[i].qty=Math.max(1,num(v));if(!persist()){state=previous;renderCart();return;}renderCart()}"),
("function removeLine(i){if(state.isClosed)return;state.cart.splice(i,1);renderCart();persist()}",
 "function removeLine(i){if(state.isClosed)return;let previous=JSON.parse(JSON.stringify(state));state.cart.splice(i,1);if(!persist()){state=previous;renderCart();return;}renderCart()}"),
("function clearCart(){if(state.isClosed)return;state.cart=[];document.getElementById('cash').value=0;document.getElementById('transfer').value=0;renderCart();persist()}",
 "function clearCart(){if(state.isClosed)return;let previous=JSON.parse(JSON.stringify(state)),cash=document.getElementById('cash').value,transfer=document.getElementById('transfer').value;state.cart=[];if(!persist()){state=previous;document.getElementById('cash').value=cash;document.getElementById('transfer').value=transfer;renderCart();return;}document.getElementById('cash').value=0;document.getElementById('transfer').value=0;renderCart()}"),
("function addDebtLine(id){if(state.isClosed)return alert('El cierre está bloqueado.');let p=state.products.find(x=>x.id===id);if(!p||p.qty<=0)return;let l=state.debtCart.find(x=>x.productId===id);if(l){if(l.qty>=p.qty)return alert('No hay más existencia disponible.');l.qty++;}else state.debtCart.push({productId:p.id,sourceProductId:p.sourceId,code:p.code,name:p.name,qty:1,priceCUP:p.priceCUP,priceUSD:p.priceUSD,costUnit:p.costUnit,costKnown:p.costKnown});renderDebtCart();persist();}",
 "function addDebtLine(id){if(state.isClosed)return alert('El cierre está bloqueado.');let p=state.products.find(x=>x.id===id);if(!p||p.qty<=0)return;let previous=JSON.parse(JSON.stringify(state)),l=state.debtCart.find(x=>x.productId===id);if(l){if(l.qty>=p.qty)return alert('No hay más existencia disponible.');l.qty++;}else state.debtCart.push({productId:p.id,sourceProductId:p.sourceId,code:p.code,name:p.name,qty:1,priceCUP:p.priceCUP,priceUSD:p.priceUSD,costUnit:p.costUnit,costKnown:p.costKnown});if(!persist()){state=previous;renderDebtCart();return;}renderDebtCart();}"),
("function debtQty(i,v){let l=state.debtCart[i],p=state.products.find(x=>x.id===l.productId);let q=Number(v);if(!Number.isInteger(q)||q<1)return alert('Cantidad inválida.');if(!p||q>p.qty)return alert('La cantidad supera el inventario disponible.');l.qty=q;renderDebtCart();persist();}",
 "function debtQty(i,v){let l=state.debtCart[i],p=state.products.find(x=>x.id===l.productId);let q=Number(v);if(!Number.isInteger(q)||q<1)return alert('Cantidad inválida.');if(!p||q>p.qty)return alert('La cantidad supera el inventario disponible.');let previous=JSON.parse(JSON.stringify(state));l.qty=q;if(!persist()){state=previous;renderDebtCart();return;}renderDebtCart();}"),
("function removeDebtLine(i){state.debtCart.splice(i,1);renderDebtCart();persist();}",
 "function removeDebtLine(i){let previous=JSON.parse(JSON.stringify(state));state.debtCart.splice(i,1);if(!persist()){state=previous;renderDebtCart();return;}renderDebtCart();}"),
("function clearDebtCart(){state.debtCart=[];renderDebtCart();persist();}",
 "function clearDebtCart(){let previous=JSON.parse(JSON.stringify(state));state.debtCart=[];if(!persist()){state=previous;renderDebtCart();return;}renderDebtCart();}"),
("let lines=state.debtCart.map(l=>({...l,revenue:l.qty*l.priceCUP,costTotal:l.costKnown?l.qty*l.costUnit:null}));let total=lines.reduce((a,l)=>a+l.revenue,0);let debt={id:uid(),number:state.debts.length+1",
 "let previous=JSON.parse(JSON.stringify(state));let lines=state.debtCart.map(l=>({...l,revenue:l.qty*l.priceCUP,costTotal:l.costKnown?l.qty*l.costUnit:null}));let total=lines.reduce((a,l)=>a+l.revenue,0);let debt={id:uid(),number:state.debts.length+1"),
("state.debts.push(debt);state.debtCart=[];if(!persist())return;renderAll();alert('Vale de deuda emitido. Inventario descontado: '+debt.number+'. Saldo pendiente: '+money(total)+' CUP.');}",
 "state.debts.push(debt);state.debtCart=[];if(!persist()){state=previous;renderAll();return;}renderAll();alert('Vale de deuda emitido. Inventario descontado: '+debt.number+'. Saldo pendiente: '+money(total)+' CUP.');}"),
("function deleteTestDebts(){let ids=[...document.querySelectorAll('.testDebtSelect:checked')].map(x=>x.value);if(!ids.length)return alert('Selecciona las deudas de prueba que deseas eliminar.');if(!confirm('Se eliminarán '+ids.length+' deudas seleccionadas de esta copia VP 0.0.4. No se restaurará inventario automáticamente. ¿Continuar?'))return;let before=state.debts.length;state.debts=state.debts.filter(d=>!ids.includes(String(d.id)));if(!persist())return;renderDebts();alert('Deudas eliminadas: '+(before-state.debts.length)+'. El inventario no fue modificado.');}",
 "function deleteTestDebts(){let ids=[...document.querySelectorAll('.testDebtSelect:checked')].map(x=>x.value);if(!ids.length)return alert('Selecciona las deudas de prueba que deseas eliminar.');if(!confirm('Se eliminarán '+ids.length+' deudas seleccionadas de esta copia VP 0.0.4. No se restaurará inventario automáticamente. ¿Continuar?'))return;let previous=JSON.parse(JSON.stringify(state)),before=state.debts.length;state.debts=state.debts.filter(d=>!ids.includes(String(d.id)));if(!persist()){state=previous;renderDebts();return;}renderDebts();alert('Deudas eliminadas: '+(before-state.debts.length)+'. El inventario no fue modificado.');}"),
]
for old, new in replacements:
    replace_once(old, new, old[:40])

html.write_text(s, encoding='utf-8')

# Make the spreadsheet engine local so Excel import/export also works offline.
admin_html = root / 'Administrador' / 'index.html'
a = admin_html.read_text(encoding='utf-8')
external = '<script src="https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js"></script>'
if a.count(external) != 1:
    raise SystemExit('Patch detenido: no se reconoce la dependencia SheetJS del Administrador.')
if not (root / 'Administrador' / 'xlsx.full.min.js').is_file():
    raise SystemExit('Falta la copia local de SheetJS; no se puede garantizar Excel offline.')
a = a.replace(external, '<script src="./xlsx.full.min.js"></script>', 1)
admin_html.write_text(a, encoding='utf-8')

admin_sw = root / 'Administrador' / 'service-worker.js'
admin_code = admin_sw.read_text(encoding='utf-8')
old_core = "'./initial-data.json']"
if admin_code.count(old_core) != 1:
    raise SystemExit('Patch detenido: no se reconoce la lista CORE del Administrador.')
admin_sw.write_text(admin_code.replace(old_core, "'./initial-data.json','./xlsx.full.min.js']", 1), encoding='utf-8')

for app, filename, old_cache, new_cache, old_prefix, new_prefix in [
    ('Administrador', 'service-worker.js', 'lbdlh-demo-administrador-20261224', 'lbdlh-demo-administrador-20261224-r1', 'lbdlh-admin-', 'lbdlh-demo-administrador-'),
    ('Dependiente', 'sw.js', 'lbdlh-demo-dependiente-20261224', 'lbdlh-demo-dependiente-20261224-r1', 'lbdlh-sales-', 'lbdlh-demo-dependiente-'),
]:
    sw = root / app / filename
    code = sw.read_text(encoding='utf-8')
    if code.count(old_cache) != 1 or code.count(old_prefix) != 1:
        raise SystemExit(f'Patch detenido: no se reconoce el service worker de {app}.')
    sw.write_text(code.replace(old_cache, new_cache, 1).replace(old_prefix, new_prefix, 1), encoding='utf-8')

for app in ('Administrador', 'Dependiente'):
    page = root / app / 'index.html'
    source = page.read_text(encoding='utf-8')
    for i, script in enumerate(re.findall(r'<script\b[^>]*>(.*?)</script>', source, re.S | re.I)):
        if script.strip():
            tmp = Path('/tmp') / f'lbdlh_{app.lower()}_{i}.js'
            tmp.write_text(script, encoding='utf-8')
            subprocess.run(['node', '--check', str(tmp)], check=True)
    sw_file = root / app / ('service-worker.js' if app == 'Administrador' else 'sw.js')
    subprocess.run(['node', '--check', str(sw_file)], check=True)
print('OK: correcciones de persistencia y caché aplicadas; scripts y service workers superan node --check.')


# Add a user-controlled update flow to both installed PWAs.
# App data (localStorage / IndexedDB) is deliberately never cleared or migrated here.
UPDATE_WIDGET = r"""
<style>
#lbdlhUpdatePanel{position:fixed;right:12px;bottom:12px;z-index:9999;display:flex;flex-direction:column;align-items:flex-end;gap:6px;font:12px system-ui;max-width:min(92vw,300px)}
#lbdlhUpdatePanel button{border:0;border-radius:10px;padding:10px 13px;background:#123b78;color:#fff;font-weight:700;box-shadow:0 3px 12px #0003}
#lbdlhUpdatePanel button[hidden]{display:none}
#lbdlhUpdateStatus{background:#fff;color:#14213d;border:1px solid #cbd5e1;border-radius:9px;padding:7px 10px;box-shadow:0 2px 8px #0002;text-align:right}
</style>
<div id="lbdlhUpdatePanel" aria-live="polite">
  <div id="lbdlhUpdateStatus">Actualizaciones: listas para comprobar</div>
  <button id="lbdlhCheckUpdate" type="button">Buscar actualización</button>
  <button id="lbdlhApplyUpdate" type="button" hidden>Actualizar ahora</button>
</div>
<script>
(()=>{
 const status=document.getElementById('lbdlhUpdateStatus');
 const check=document.getElementById('lbdlhCheckUpdate');
 const apply=document.getElementById('lbdlhApplyUpdate');
 let registration=null,refreshing=false;
 const say=t=>{status.textContent=t};
 const sync=()=>{
   const waiting=registration&&registration.waiting;
   apply.hidden=!waiting;
   check.hidden=!!waiting;
   if(waiting)say('Hay una actualización lista. Tus datos se conservarán.');
 };
 if(!('serviceWorker' in navigator)){say('Actualización automática no disponible en este navegador.');check.disabled=true;return;}
 navigator.serviceWorker.ready.then(reg=>{
   registration=reg;
   sync();
   reg.addEventListener('updatefound',()=>{
     const worker=reg.installing;
     if(!worker)return;
     say('Descargando actualización…');
     worker.addEventListener('statechange',()=>{
       if(worker.state==='installed'){
         if(navigator.serviceWorker.controller){say('Actualización lista para instalar.');sync();}
         else say('Aplicación preparada para uso offline.');
       }
     });
   });
 }).catch(()=>say('No se pudo comprobar el servicio de actualización.'));
 check.addEventListener('click',async()=>{
   if(!navigator.onLine){say('Conéctate a Internet para buscar actualizaciones.');return;}
   check.disabled=true;say('Buscando una versión nueva…');
   try{
     if(!registration)registration=await navigator.serviceWorker.ready;
     await registration.update();
     setTimeout(()=>{
       sync();
       if(!registration.waiting&&!registration.installing)say('La aplicación ya está actualizada.');
       check.disabled=false;
     },1200);
   }catch(e){say('No se pudo buscar. Comprueba tu conexión e inténtalo otra vez.');check.disabled=false;}
 });
 apply.addEventListener('click',()=>{
   if(!registration||!registration.waiting){sync();return;}
   if(!confirm('Se instalará la actualización y la aplicación se reiniciará. Las ventas, el inventario y los demás datos guardados no se borrarán. ¿Continuar?'))return;
   say('Aplicando actualización…');
   registration.waiting.postMessage({type:'LBDLH_SKIP_WAITING'});
 });
 navigator.serviceWorker.addEventListener('controllerchange',()=>{
   if(refreshing)return;
   refreshing=true;
   location.reload();
 });
 window.addEventListener('online',()=>{if(registration)say('Conexión disponible. Puedes buscar actualizaciones.');});
})();
</script>
"""

def add_update_widget(app_name: str, sw_name: str, cache_name: str):
    page = root / app_name / 'index.html'
    source = page.read_text(encoding='utf-8')
    if 'lbdlhUpdatePanel' not in source:
        if '</body>' not in source:
            raise SystemExit(f'No se reconoce el cierre de body en {app_name}.')
        before, after = source.rsplit('</body>', 1)
        source = before + UPDATE_WIDGET + '\n</body>' + after
        page.write_text(source, encoding='utf-8')
    sw = root / app_name / sw_name
    code = sw.read_text(encoding='utf-8')
    # New cache generation makes the browser download the revised app shell.
    if code.count(cache_name) != 1:
        raise SystemExit(f'No se reconoce la versión de caché de {app_name}.')
    next_cache = cache_name + '-r2-' + os.environ.get('GITHUB_RUN_NUMBER', 'dev')
    code = code.replace(cache_name, next_cache, 1)
    code = code.replace(".then(()=>self.skipWaiting())", "")
    if "LBDLH_SKIP_WAITING" not in code:
        code += "\nself.addEventListener('message',event=>{if(event.data&&event.data.type==='LBDLH_SKIP_WAITING')self.skipWaiting();});\n"
    sw.write_text(code, encoding='utf-8')

add_update_widget('Administrador', 'service-worker.js', 'lbdlh-demo-administrador-20261224-r1')
add_update_widget('Dependiente', 'sw.js', 'lbdlh-demo-dependiente-20261224-r1')

# Re-check both app scripts and workers after adding the updater.
for app in ('Administrador', 'Dependiente'):
    page = root / app / 'index.html'
    source = page.read_text(encoding='utf-8')
    for i, script in enumerate(re.findall(r'<script\b[^>]*>(.*?)</script>', source, re.S | re.I)):
        if script.strip():
            tmp = Path('/tmp') / f'lbdlh_update_{app.lower()}_{i}.js'
            tmp.write_text(script, encoding='utf-8')
            subprocess.run(['node', '--check', str(tmp)], check=True)
    worker = root / app / ('service-worker.js' if app == 'Administrador' else 'sw.js')
    subprocess.run(['node', '--check', str(worker)], check=True)
print('OK: sistema de actualización manual incorporado en ambas PWA; datos locales no se borran.')


# Install the custom launcher icons in both PWAs (192px + 512px).
import json
for app_name, stem in (('Administrador', 'admin-icon'), ('Dependiente', 'dependiente-icon')):
    app_dir = root / app_name
    icon_entries = []
    for size in (192, 512):
        icon_name = f'{stem}-{size}.png'
        icon_path = app_dir / icon_name
        if not icon_path.is_file() or icon_path.stat().st_size < 1000:
            raise SystemExit(f'Falta el icono requerido: {icon_path}')
        icon_entries.append({
            'src': icon_name,
            'sizes': f'{size}x{size}',
            'type': 'image/png',
            'purpose': 'any'
        })
    manifest_path = app_dir / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['icons'] = icon_entries
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    sw_path = app_dir / ('service-worker.js' if app_name == 'Administrador' else 'sw.js')
    sw_code = sw_path.read_text(encoding='utf-8')
    core_match = re.search(r"^const CORE=(\[[^\n]*\]);?$", sw_code, re.M)
    if not core_match:
        raise SystemExit(f'No se encontró una lista CORE válida en {app_name}')
    core_items = re.findall(r"'([^']*)'", core_match.group(1))
    if not core_items:
        raise SystemExit(f'La lista CORE de {app_name} está vacía o mal formada.')
    for icon_name in (f'{stem}-192.png', f'{stem}-512.png'):
        relative = './' + icon_name
        if relative not in core_items:
            core_items.append(relative)
    new_core = 'const CORE=[' + ','.join(repr(item) for item in core_items) + ']'
    sw_code = sw_code[:core_match.start()] + new_core + sw_code[core_match.end():]
    sw_path.write_text(sw_code, encoding='utf-8')

    page_path = app_dir / 'index.html'
    page = page_path.read_text(encoding='utf-8')
    if app_name == 'Administrador':
        page = page.replace('<link rel="apple-touch-icon" href="./demo-icon.svg">',
                            '<link rel="apple-touch-icon" href="./admin-icon-192.png">')
    elif '<link rel="apple-touch-icon"' not in page:
        page = page.replace('<link rel="manifest" href="manifest.json">',
                            '<link rel="manifest" href="manifest.json"><link rel="apple-touch-icon" href="./dependiente-icon-192.png">', 1)
    page_path.write_text(page, encoding='utf-8')

# Final validation MUST run after every manifest and service-worker modification.
for app_name in ('Administrador', 'Dependiente'):
    app_dir = root / app_name
    manifest = json.loads((app_dir / 'manifest.json').read_text(encoding='utf-8'))
    for icon in manifest.get('icons', []):
        if not (app_dir / icon['src']).is_file():
            raise SystemExit(f"Icono declarado pero ausente en {app_name}: {icon['src']}")
    sw_path = app_dir / ('service-worker.js' if app_name == 'Administrador' else 'sw.js')
    subprocess.run(['node', '--check', str(sw_path)], check=True)
    page = (app_dir / 'index.html').read_text(encoding='utf-8')
    for i, script in enumerate(re.findall(r'<script\b[^>]*>(.*?)</script>', page, re.S | re.I)):
        if script.strip():
            tmp = Path('/tmp') / f'lbdlh_final_{app_name.lower()}_{i}.js'
            tmp.write_text(script, encoding='utf-8')
            subprocess.run(['node', '--check', str(tmp)], check=True)
print('OK FINAL: manifests JSON, iconos declarados, JavaScript de ambas PWA y service workers validados después de todos los cambios.')
