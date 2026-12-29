// node webget.mjs PROGRAMME DOSSIER : sort la page web (fichiers brotli rangés à la suite, avec leur table) d'un exécutable officiel d'OpenCode
import fs from "node:fs"
import path from "node:path"
import { brotliDecompressSync } from "node:zlib"
const [exe, out] = process.argv.slice(2)
const all = fs.readFileSync(exe)
let index, body
for (let at = all.indexOf('"boot.js":['); at > 0 && !index; at = all.indexOf('"boot.js":[', at + 1)) {
  // la table commence par sa longueur (4 octets), juste avant son accolade
  for (let i = at; i > at - 400_000 && i > 4; i--) {
    if (all[i] !== 0x7b) continue
    const size = all.readUInt32LE(i - 4)
    if (size < 100 || size > 2_000_000 || all[i + size - 1] !== 0x7d) continue
    try { index = JSON.parse(all.toString("utf8", i, i + size)); body = i + size; break } catch {}
  }
}
if (!index?.["app_bg.wasm"]) throw new Error("Pas de page web dans ce programme.")
const root = path.resolve(out)
let n = 0, bytes = 0
for (const [name, [offset, size]] of Object.entries(index)) {
  const file = path.resolve(root, name)
  if (!file.startsWith(root + path.sep)) throw new Error("Nom de fichier refusé : " + name)
  const data = brotliDecompressSync(all.subarray(body + offset, body + offset + size))
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, data)
  n++; bytes += data.length
}
console.log(`${n} fichiers, ${(bytes / 1e6).toFixed(0)} Mo`)
