import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent))
from lib import *
# les textes que le serveur envoie à l'écran (ceux que le modèle lit restent en anglais)
rep("core/src/plugin/command.ts", ('"guided AGENTS.md setup"', '"créer le fichier AGENTS.md du projet, pas à pas"'),
    ('"review changes [commit|branch|pr], defaults to uncommitted"', '"relire les modifications [commit|branche|pr], par défaut celles pas encore validées"'))
rep("core/src/plugin/goal.ts", ('"keep working until an objective is met [pause|resume|clear]"', '"travailler jusqu\'à ce qu\'un objectif soit atteint [pause|resume|clear]"'),
    ('description: `Goal: ${', 'description: `Objectif : ${'))
rep("core/src/tool/plugin/automation.ts", ('"create an automation, or list, update, pause, resume and delete this project\'s automations"', '"créer une tâche automatique, ou lister, modifier, mettre en pause et supprimer celles du projet"'))
rep("core/src/automation.ts", ('`Automation "${paused.name}" paused`', '`Tâche automatique « ${paused.name} » en pause`'))
rep("core/src/tool/plugin/question.ts", ('title: "Questions"', 'title: "Questions"'))
rep("core/src/tool/plugin/websearch.ts", ('title: "Web Search"', 'title: "Recherche web"'), ('`Allow search via ${', '`Autoriser la recherche avec ${'),
    ('"Choose another provider"', '"Choisir un autre service"'), ('"Disable web search"', '"Désactiver la recherche web"'), ('"Choose a web search provider"', '"Choisir le service de recherche web"'))
rep("tui/src/component/dialog-agent.tsx", ("description: item.description,", "description: agentText(item.description),"), ("export function DialogAgent", 'import { agentText } from "../util/french"\n\nexport function DialogAgent'))
new("tui/src/util/french.ts", '''/** Les textes d'agents écrits pour le modèle, en anglais, dans leur version courte pour l'écran. */
const TEXTS: Record<string, string> = {
  "The default agent.": "L'agent de base : il lit, modifie et lance des commandes selon les permissions.",
  "General-purpose agent": "Pour les recherches complexes et les travaux en plusieurs étapes, en parallèle.",
  "Read-only search agent": "Cherche dans tout le projet sans rien modifier.",
  "Read-only agent for exploring": "Prépare un plan sans modifier le code.",
}

export function agentText(text?: string) {
  const key = Object.keys(TEXTS).find((start) => text?.startsWith(start))
  return key ? TEXTS[key] : text
}
''')
rep("util/src/session-title-fallback.ts",
    ('  return info.title ?? fallback(info)\n', '  return info.title && !pattern.test(info.title) ? info.title : displayLabel(info)\n'),
    ('  if (!info.title) return info.parentID ? "Child session" : "New session"\n  return info.title.match(pattern)?.[1] ?? info.title\n',
     '  if (!info.title || pattern.test(info.title)) return info.parentID || info.title?.startsWith("Child") ? "Sous-session" : "Nouvelle session"\n  return info.title\n'))
rep("cli/src/services/port-owner.ts", ("/^(opencode.*|bun)\\.exe$/i", "/^(elobot-code|opencode.*|bun)\\.exe$/i"), ("end opencode.exe, opencode-cli.exe or bun.exe in", "end elobot-code.exe in"))
rep("tui/src/component/dialog-integration.tsx", ('category = "Popular"', 'category = "Les plus utilisés"'))
rep("tui/src/component/dialog-session-list.tsx", ('date === today ? "Today" : date)', 'date === today ? "Aujourd\'hui" : new Date(session.time.updated).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" }))'))
rep("tui/src/component/dialog-mcp.tsx", ('return "disconnect"\n', 'return "déconnecter"\n'), ('return "retry"\n', 'return "réessayer"\n'), ('return "sign in"\n', 'return "se connecter"\n'), ('return "connect"\n', 'return "connecter"\n'))
rep("tui/src/component/dialog-config.tsx",
    ('    description: "Whether spinners and transitions animate",\n    default: false,', '    description: "Whether spinners and transitions animate",\n    default: true,'),
    ('(setting.labels?.[index] ?? String(current))', '(setting.labels?.[index] ?? WORDS[String(current)] ?? String(current))'),
    ('export function DialogConfig', '''/** Les valeurs des réglages, telles qu'on les montre ; le fichier garde les mots d'origine. */
const WORDS: Record<string, string> = {
  system: "comme le système", dark: "sombre", light: "clair", hide: "cachée", show: "montrée", auto: "auto", none: "aucun",
  source: "tel quel", rendered: "mis en forme", low: "peu", medium: "moyen", high: "tout", compact: "compact", full: "complet",
  cwd: "ce dossier", global: "partout", horizontal: "horizontal", vertical: "vertical", launch: "dossier de départ", inherit: "dossier de la session",
  manual: "manuelle", select: "à la sélection", primary: "sélection de Linux", both: "les deux", word: "par mot", off: "non", on: "oui",
  prompt: "demander", autoaccept: "tout accepter", status: "état", numbers: "numéros", split: "deux colonnes", unified: "une colonne",
}

export function DialogConfig'''))
rep("tui/src/routes/session/permission.tsx", ('"minimize" : "fullscreen"', '"réduire" : "agrandir"'))
# Un service qui vient de démarrer n'a pas encore lu le dossier : on lui laisse 3 secondes avant de dire qu'il n'y a rien.
rep("cli/src/commands/handlers/mcp/list.ts",
    ('    const response = yield* Effect.promise(() => client.mcp.list({ location: { directory: process.cwd() } }))\n',
     '''    const list = () => client.mcp.list({ location: { directory: process.cwd() } })
    const response = yield* Effect.promise(async () => {
      const end = Date.now() + 3000
      let found = await list()
      while (Date.now() < end && (!found.data.length || found.data.some((server) => server.status.status === "pending"))) {
        await new Promise((next) => setTimeout(next, 200))
        found = await list()
      }
      return found
    })
'''),
    ('      return "needs authentication"\n', '      return "connexion à faire"\n'),
    ('      return `failed: ${status.error}`\n    default:\n      return status.status\n',
     '      return `en échec : ${status.error}`\n    case "connected":\n      return "connecté"\n    case "disabled":\n      return "désactivé"\n    default:\n      return "en cours"\n'))
