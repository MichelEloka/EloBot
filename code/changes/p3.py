import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).parent))
from lib import *
# les textes assemblés par morceaux, que la table ne peut pas traduire
rep("tui/src/util/permission.ts", ('return "Reject"', 'return "Refuser"'), ('return "Confirm"', 'return "Confirmer"'), ('return "Cancel"', 'return "Annuler"'))
rep("tui/src/routes/session/activity-summary.ts",
    ('return "Thinking…"', 'return "Réflexion…"'),
    ('  const noun = name === "shell" ? "command" : name === "execute" ? "code" : name\n  return `${part.state.status === "streaming" ? "Preparing" : "Running"} ${noun}…`\n',
     '  const noun = name === "shell" ? "commande" : name === "execute" ? "code" : name\n  return `${part.state.status === "streaming" ? "Préparation" : "En cours"} : ${noun}…`\n'),
    ('      .map(([name, count]) => `${count} ${name}${count === 1 ? "" : "s"}`)\n',
     '      .map(([name, count]) => `${count} ${NOUNS[name as keyof typeof counts][count > 1 ? 1 : 0]}`)\n'),
    ('/** Status for a running item,', 'const NOUNS = {\n  command: ["commande", "commandes"],\n  edit: ["modification", "modifications"],\n  thought: ["réflexion", "réflexions"],\n'
     '  read: ["lecture", "lectures"],\n  tool: ["outil", "outils"],\n  instruction: ["consigne", "consignes"],\n} as const\n\n/** Status for a running item,'))
rep("tui/src/routes/session/index.tsx", ('return "Collapse thinking"', 'return "Replier la réflexion"'), ('return "Expand thinking"', 'return "Déplier la réflexion"'),
    ('if (source() === "shell") return "Shell"', 'if (source() === "shell") return "Commande"'), ('?? "Instructions updated"', '?? "Consignes mises à jour"'))
rep("tui/src/component/prompt/index.tsx", ('`Ask anything… "${', '`Demande ce que tu veux… « ${'), ('% list().length]}"`', '% list().length]} »`'))
rep("tui/src/feature-plugins/system/stats.tsx", ('metric.label === "best streak" ? " days"', 'metric.label === "best streak" ? " jours"') if False else ('metric.label', 'metric.label', (R / "tui/src/feature-plugins/system/stats.tsx").read_text(encoding="utf-8").count("metric.label")))
rep("tui/src/mini/entry.body.ts", ('const mark = "Thinking:"', 'const mark = "Réflexion :"'), ('_Thinking:_', '_Réflexion :_'))
rep("tui/src/mini/stream-v2.transport.ts", ('? "Thinking: " : ""', '? "Réflexion : " : ""'))
rep("tui/src/mini/footer.prompt.tsx", ('`Ask anything, / for commands, @ for context${', '`Demande ce que tu veux, / pour les commandes, @ pour un fichier${'))
rep("tui/src/routes/session/group-view.tsx", (': "Thinking"}', ': "Réflexion"}', 2))
rep("tui/src/routes/session/index.tsx", ('_Thinking:_', '_Réflexion :_'))
rep("tui/src/component/dialog-stash.tsx", ('"just now"', '"à l\'instant"'), ('`${minutes}m ago`', '`il y a ${minutes} min`'), ('`${hours}h ago`', '`il y a ${hours} h`'), ('`${days}d ago`', '`il y a ${days} j`'))
