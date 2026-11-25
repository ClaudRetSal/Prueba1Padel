"""Genera la versión de PRUEBA de PadNet (artefacto de Claude) a partir de index.html.

La versión real (index.html) usa Firebase. La de prueba usa la base de datos propia de Claude,
con datos separados, e incrusta las imágenes porque el artefacto no tiene los archivos del sitio.
Así cada cambio se hace una sola vez, en index.html, y la versión de prueba se obtiene con:

    python3 herramientas/generar_prueba.py salida.html
"""
import base64
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
salida = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "padel-app-prueba.html")
s = (RAIZ / "index.html").read_text(encoding="utf-8")


def cambiar(viejo, nuevo):
    global s
    assert s.count(viejo) == 1, ("no se encontró una sola vez:", viejo[:80])
    s = s.replace(viejo, nuevo)


def incrustada(archivo, tipo):
    return f"data:{tipo};base64," + base64.b64encode((RAIZ / archivo).read_bytes()).decode()


# 1. Sin manifiesto, íconos de instalación ni SDK de Firebase
s, n = re.subn(r'<link rel="manifest".*?firebase-firestore-compat\.js"[^\n]*\n', "", s, flags=re.S)
assert n == 1, "bloque de Firebase en <head>"

# 2. Imágenes dentro del archivo
cambiar('<source srcset="logo-padnet.webp" type="image/webp"><img src="logo-padnet.png"',
        '<img src="' + incrustada("logo-padnet.webp", "image/webp") + '"')
cambiar('src="foto-padel.jpg"', 'src="' + incrustada("foto-padel.jpg", "image/jpeg") + '"')
cambiar('src="icon-192.png"', 'src="' + incrustada("icon-192.png", "image/png") + '"')

# 3. Base de datos de Claude en vez de Firebase
cambiar('async function init(){\n  if(await conectarFirestore()) render();\n}', '''// VERSIÓN DE PRUEBA: base de datos propia de Claude (datos de prueba, separados de Firebase).
// No tiene transacciones: se simulan leyendo primero y escribiendo después.
function crearDbClaude(cdb){
  if(!cdb) return null;
  const copia=s=>({id:s.id, exists:s.exists, data:()=>s.exists?structuredClone(s.data()):undefined});
  const leerCol=async(path,prefijo)=>{
    const r=await cdb.collection(path).get();
    const docs=r.docs.filter(d=>!prefijo||d.id.startsWith(prefijo)).map(copia);
    return {docs, size:docs.length, empty:!docs.length};
  };
  const doc=p=>({ get:async()=>copia(await cdb.doc(p).get()), set:d=>cdb.doc(p).set(d), delete:()=>cdb.doc(p).delete() });
  return {
    doc, collection:p=>({get:()=>leerCol(p)}), coleccionPrefijo:leerCol, async precargar(){},
    async transaccion(fn){
      const escr=[]; const r=await fn({get:p=>doc(p).get(), set:(p,d)=>escr.push([p,d])});
      for(const [p,d] of escr) await cdb.doc(p).set(d);
      return r;
    }
  };
}
async function init(){
  try{ db=crearDbClaude(await claude.use("db")); }catch(e){ db=null; }
  if(!db){ document.getElementById("app").innerHTML=`<div class="card err">No se pudo conectar a la base de datos de prueba. Recarga la página.</div>`; return; }
  render();
}''')

# 4. Se marca como prueba en el encabezado
s, n = re.subn(r'>(v\d{4}-\d{2}-\d{2}-dis\d+)<', r'>PRUEBA · \1<', s)
assert n == 1, "versión en el encabezado"

salida.write_text(s, encoding="utf-8")
print("Versión de prueba generada:", salida, f"({len(s)//1024} KB)")
