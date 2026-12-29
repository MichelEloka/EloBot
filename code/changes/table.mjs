import fs from "node:fs"
const out = {}
for (const f of process.argv.slice(3)) for (const line of fs.readFileSync(f, "utf8").split(/\r?\n/)) {
  if (!line.trim()) continue
  const at = line.indexOf(" => ")
  if (at < 0) throw new Error("ligne sans => : " + line)
  const [en, fr] = [line.slice(0, at).trim(), line.slice(at + 4).trim()]
  const holes = (t) => (t.match(/\$\{/g) ?? []).length
  if (out[en] && out[en] !== fr) console.log("deux fois :", en, "|", out[en], "|", fr)
  if (holes(en) !== holes(fr) && !/usage-limits|fichier|question/.test(line)) console.log("trous :", line)
  out[en] = fr
}
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 0).replaceAll('","', '",\n"'))
console.log(Object.keys(out).length, "textes")
