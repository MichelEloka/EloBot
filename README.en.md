<p align="center"><img src="assets/logo.png" width="120" alt="EloBot logo: a small winking robot"></p>

<h1 align="center">EloBot</h1>

<p align="center">Your AI model, on your PC: to chat, and to code.<br>
Windows, Linux and macOS · <a href="README.md">Français</a></p>

![EloBot's terminal interface](docs/images/terminal.png)

EloBot runs large language models on an ordinary PC. It brings together:

- **a chat**, in the terminal and in the browser;
- **EloBot Code**, a coding agent that reads your project, writes the code and runs commands;
- **model installation**, showing which ones fit in your PC's memory;
- **connections to your tools**: Claude Code, Codex, Copilot, OpenCode, Qwen Code, Cline, VS Code and others.

The model, your chats and your settings stay on the PC. The computing is done by the
[PolyStrata](https://github.com/simplexai-labs/PolyStrata) engine, which splits the model between the graphics card and the RAM.

**EloBot's interface and its detailed documentation are in French.** This page covers the essentials.

## Install

You need [Git](https://git-scm.com). The installer handles the rest: Python, the engine, the `elobot` command and EloBot Code.

**Windows**, in PowerShell:

```powershell
git clone https://github.com/MichelEloka/EloBot.git
cd EloBot
.\install.cmd
```

**Linux and macOS**:

```sh
git clone https://github.com/MichelEloka/EloBot.git
cd EloBot
./install.sh
```

Then open a new terminal:

```
elobot doctor      check the graphics card, memory and disk
elobot install     pick a first model (an 11 GB download or more)
elobot             the full interface
```

Options: `--no-code` (without EloBot Code), `--build` (compile EloBot Code here instead of downloading it, needs Node.js), `--no-path` (do not add
the command to the PATH), `--uninstall` (remove the command).

### Requirements

| | Minimum |
|---|---|
| Windows 10 or 11, Linux | an NVIDIA RTX card (20 series or newer) with 8 GB of memory, or a recent AMD Radeon card |
| macOS 15 or newer | an Apple chip (M1 or newer) and Apple's tools: `xcode-select --install` |
| RAM | 32 GB for 35-billion-parameter models such as Qwen4 |
| Disk | 40 GB free, on an SSD |

### What has been tested

| System | EloBot and EloBot Code | A real model |
|---|---|---|
| Windows 11 | yes | yes: RTX 5070 Laptop 8 GB, 32 GB of RAM, up to 109 tokens/s |
| Linux (Ubuntu 22.04 and 24.04) | yes, by the automated tests | not yet |
| macOS 15 (Apple chip) | yes, by the automated tests | not yet; PolyStrata is in beta there |

## Use

```
elobot                     the full interface, in the terminal
elobot web                 the chat page, in the browser
elobot code                EloBot Code, in the current folder
elobot code claude         another coding agent, with your model
elobot "your question"     a direct answer
elobot stop                stop everything and free the graphics card
elobot help                every command
```

`Ctrl+K` opens the menu of every feature. Any other tool can use the server: OpenAI format at `http://127.0.0.1:8081/v1`, Anthropic format at
`http://127.0.0.1:8081`.

> [!WARNING]
> EloBot Code edits files and runs commands **without asking**, like OpenCode, which it comes from. To make it ask first, put this in
> `data/code/config/elobot.json`:
>
> ```json
> { "permissions": [
>   { "action": "edit", "resource": "*", "effect": "ask" },
>   { "action": "shell", "resource": "*", "effect": "ask" }
> ] }
> ```

## Going further

[Architecture](docs/architecture.md), [contributing](CONTRIBUTING.md), [installation details](docs/installation.md) and
[speed settings](docs/vitesse.md) are in French. [Issues](https://github.com/MichelEloka/EloBot/issues) in English are welcome.

## License

[MIT](LICENSE). EloBot Code is a modified copy of [OpenCode](https://github.com/anomalyco/opencode) 2.6.7, under its
[MIT license](code/LICENSE-OpenCode); it is not made or supported by the OpenCode team. PolyStrata is also MIT and is downloaded from its own
repository. [Antchonk](https://github.com/Makdok/antchonk) (MIT), by Makdok, runs Mistral 5 Nano on Windows and is downloaded with that model. Each model has its own license, shown before you install it.
