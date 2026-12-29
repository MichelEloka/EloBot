// Les textes affichés de la copie : `list` les sort, `apply` les remplace par la table (nom EloBot partout, français où il existe).
import fs from "node:fs"
import path from "node:path"
import { createRequire } from "node:module"

const [mode, repo, table] = process.argv.slice(2)
const ts = createRequire(path.resolve(repo, "package.json"))("typescript")
const ROOTS = ["packages/tui/src", "packages/cli/src"]
const SKIP = /storybook|simulation|devtools|perf|assets|\/test|\.d\.ts|mini\/demo|tui\/src\/config\/(index|v1)|tui\/src\/plugin\/runtime|cli\/src\/(acp|node)\//
const PROPS = new Set("titlePlaceholder group provider model once always reject allow deny title description placeholder label message category body hint footer text detail details header subtitle empty emptyMessage name retry fallback note heading confirm cancel warning reason summary shell normal labels status state".split(" "))
const CALLS = new Set("Error UpgradeError fail intro outro info warn error success message step cancel start stop show notify write log set push withDescription annotate row field label pluralize".split(" "))
const norm = (s) => s.replace(/\s+/g, " ").trim()
const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
  const p = path.join(dir, e.name)
  if (SKIP.test(p.replaceAll("\\", "/") + (e.isDirectory() ? "/" : ""))) return []
  return e.isDirectory() ? walk(p) : /\.tsx?$/.test(e.name) ? [p] : []
})

/** Chaque texte montré : son nœud, sa sorte, et ce qu'il contient tel qu'écrit. */
function texts(source) {
  const found = []
  const seen = new Set()
  const add = (node, kind, raw) => {
    if (seen.has(node) || !/[A-Za-z]{2}/.test(raw)) return
    seen.add(node)
    found.push({ node, kind, raw })
  }
  const lits = (x, kind) => {
    if (!x) return
    if (ts.isStringLiteralLike(x)) add(x, kind, x.text)
    else if (ts.isTemplateExpression(x)) {
      add(x, kind + "`", x.getText().slice(1, -1))
      x.templateSpans.forEach((s) => inner(s.expression, kind))
    } else if (ts.isJsxExpression(x) || ts.isParenthesizedExpression(x) || ts.isAsExpression(x)) lits(x.expression, kind)
    else inner(x, kind)
  }
  const inner = (x, kind) => {
    if (ts.isConditionalExpression(x)) (lits(x.whenTrue, kind), lits(x.whenFalse, kind))
    else if (ts.isBinaryExpression(x) && ["+", "??", "||", "&&"].includes(x.operatorToken.getText())) (lits(x.left, kind), lits(x.right, kind))
    else if (ts.isArrowFunction(x) && !ts.isBlock(x.body)) lits(x.body, kind)
    else if (ts.isArrayLiteralExpression(x)) x.elements.forEach((e) => lits(e, kind))
    else if (ts.isParenthesizedExpression(x)) lits(x.expression, kind)
  }
  const visit = (n) => {
    if (ts.isJsxText(n)) add(n, "jsx", n.text)
    if (ts.isJsxExpression(n) && n.expression && !ts.isJsxAttribute(n.parent)) lits(n.expression, "jsxe")
    if ((ts.isPropertyAssignment(n) || ts.isJsxAttribute(n)) && n.initializer && PROPS.has(n.name.getText())) lits(n.initializer, n.name.getText())
    if ((ts.isCallExpression(n) || ts.isNewExpression(n)) && n.arguments?.length) {
      const name = ts.isPropertyAccessExpression(n.expression) ? n.expression.name.text : n.expression.getText()
      if (CALLS.has(name)) n.arguments.slice(0, 2).forEach((a) => lits(a, `${name}()`))
    }
    // Un texte en plusieurs lignes : `["…", "…"].join(EOL)`
    if (ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression) && n.expression.name.text === "join" && ts.isArrayLiteralExpression(n.expression.expression))
      n.expression.expression.elements.forEach((e) => lits(ts.isSpreadElement(e) ? e.expression : e, "join"))
    // Les fonctions qui rendent un texte : `return "…"`, et les constantes en phrase.
    if (ts.isReturnStatement(n) && n.expression) lits(n.expression, "return")
    if (ts.isVariableDeclaration(n) && n.initializer) lits(n.initializer, "const")
    if (ts.isArrowFunction(n) && !ts.isBlock(n.body)) lits(n.body, "=>")
    ts.forEachChild(n, visit)
  }
  visit(source)
  return found
}
const parse = (file) => {
  const text = fs.readFileSync(file, "utf8")
  return ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS)
}

/** Le nom : EloBot Code, sauf pour les services en ligne d'OpenCode, qui gardent le leur. */
export function brand(text) {
  return text
    .replace(/\bOpenCode(?! (Go|Console|Zen|Web Search|account|background service\b.*install)\b)(?!-)/g, "EloBot Code")
    .replace(/`opencode(?=[ `])/g, "`elobot code")
    .replace(/(Usage: |run |Run )opencode(?= )/g, "$1elobot code")
    .replace(/^opencode (?=(mini|acp|stats|run|serve|-s )\b)/g, "elobot code ")
    .replace(/\bopencode(?= -s \$)/g, "elobot code")
}

if (mode === "list") {
  const rows = new Map()
  for (const root of ROOTS) for (const file of walk(path.join(repo, root)))
    for (const { kind, raw } of texts(parse(file))) {
      const key = norm(raw)
      const row = rows.get(key) ?? { files: new Set(), kinds: new Set() }
      row.files.add(path.relative(path.join(repo, "packages"), file).replaceAll("\\", "/").replace("/src/", "/"))
      row.kinds.add(kind)
      rows.set(key, row)
    }
  for (const [text, { files, kinds }] of rows) console.log([[...files].slice(0, 3).join(","), [...kinds].join(","), text].join("\t"))
} else {
  const fr = JSON.parse(fs.readFileSync(table, "utf8"))
  const used = new Set()
  let changed = 0, total = 0
  for (const root of ROOTS) for (const file of walk(path.join(repo, root))) {
    const source = parse(file)
    const edits = []
    for (const { node, kind, raw } of texts(source)) {
      const key = norm(raw)
      // Un mot seul peut être une valeur du programme : on ne le traduit que là où il est sûrement affiché.
      const shown = /^(jsxe?|titlePlaceholder|group|label|labels|title|footer|hint|placeholder|description|message|category|header|body|text|action|empty|emptyMessage|[a-zA-Z]+\(\))`?$/.test(kind) && kind !== "set()" && kind !== "push()"
      const hit = Object.hasOwn(fr, key) && (shown || key.includes(" "))
      if (hit) used.add(key)
      const value = brand(hit ? fr[key] : raw)
      if (value === raw) continue
      const start = node.getStart(source, false), end = node.getEnd()
      if (ts.isJsxText(node)) {
        const [, before, , after] = /^(\s*)([^]*?)(\s*)$/.exec(raw)
        // Un blanc sur plusieurs lignes ne s'affiche pas ; sur une seule, il compte.
        const text = hit ? value.replaceAll("{", '{"{"}').replaceAll(">", '{">"}') : value.trim()
        edits.push([node.pos, end, before + text + after])
      } else if (kind.endsWith("`")) edits.push([start, end, "`" + (hit ? keep(raw, value) : value) + "`"])
      else {
        const text = JSON.stringify(hit ? keep(raw, value) : value)
        edits.push([start, end, ts.isJsxAttribute(node.parent) ? `{${text}}` : text])
      }
    }
    if (!edits.length) continue
    // Un texte peut en contenir un autre (gabarits) : on garde le plus grand s'il est traduit, sinon les petits.
    edits.sort((a, b) => a[0] - b[0] || b[1] - a[1])
    let text = fs.readFileSync(file, "utf8"), limit = Infinity
    const kept = []
    for (const e of edits) if (!kept.length || e[0] >= kept.at(-1)[1]) kept.push(e)
    for (const [start, end, value] of kept.reverse()) text = text.slice(0, start) + value + text.slice(end)
    fs.writeFileSync(file, text)
    changed++; total += kept.length
  }
  const unused = Object.keys(fr).filter((k) => !used.has(k))
  console.log(`${total} textes changés dans ${changed} fichiers ; ${used.size} traductions employées${unused.length ? `, ${unused.length} sans place : ${unused.slice(0, 12).join(" | ")}` : ""}`)
}
/** Les blancs du début et de la fin comptent dans une phrase coupée en morceaux. */
function keep(raw, value) {
  return /^\s*/.exec(raw)[0] + value.trim() + (/\S/.test(raw) ? /\s*$/.exec(raw)[0] : "")
}
