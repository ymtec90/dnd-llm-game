import { existsSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const frontend = join(root, "frontend");
const distIndex = join(frontend, "dist", "index.html");
const apiHost = process.env.API_HOST || "127.0.0.1";
const apiPort = process.env.API_PORT || "8765";
const webPort = process.env.FRONTEND_PORT || "5173";
const ollamaHost = (process.env.OLLAMA_HOST || "http://127.0.0.1:11434").replace(/\/+$/, "");
const apiUrl = `http://${apiHost}:${apiPort}`;
const webUrl = `http://localhost:${webPort}`;
const singleServerMode = process.argv.includes("--single");
const skipBrowser = process.env.NO_OPEN_BROWSER === "1";
const isWindows = process.platform === "win32";
const uvCacheDir = join(root, ".uv-cache");
const venvPython = isWindows
  ? join(root, ".venv", "Scripts", "python.exe")
  : join(root, ".venv", "bin", "python");

function canRun(cmd: string[]): boolean {
  try {
    const probe = Bun.spawnSync({
      cmd,
      stdout: "ignore",
      stderr: "ignore"
    });
    return probe.exitCode === 0;
  } catch {
    return false;
  }
}

function commandExists(command: string): boolean {
  if (isWindows) {
    if (canRun(["where", command])) return true;
  } else if (canRun(["which", command])) {
    return true;
  }

  const pathEnv = process.env.PATH || "";
  const sep = isWindows ? ";" : ":";
  for (const dir of pathEnv.split(sep)) {
    const filePath = join(dir, command);
    const winFilePath = join(dir, `${command}.exe`);
    try {
      if (existsSync(filePath) && statSync(filePath).isFile()) return true;
      if (isWindows && existsSync(winFilePath) && statSync(winFilePath).isFile()) return true;
    } catch {
      // ignora diretórios inacessíveis
    }
  }

  return command === "bun";
}

function findPython(): string[] {
  const candidates = isWindows ? [["py", "-3"], ["python"], ["python3"]] : [["python3"], ["python"]];
  for (const candidate of candidates) {
    if (canRun([...candidate, "--version"])) return candidate;
  }
  console.error("Python 3.11+ é obrigatório e não foi encontrado no PATH.");
  console.error("Instale o Python em https://www.python.org/downloads/ e tente novamente.");
  process.exit(1);
}

function findUv(python: string[]): string[] {
  if (canRun(["uv", "--version"])) return ["uv"];
  if (canRun([...python, "-m", "uv", "--version"])) return [...python, "-m", "uv"];
  console.log("uv não encontrado. Instalando uv via Python...");
  runChecked([...python, "-m", "pip", "install", "uv"]);
  if (canRun([...python, "-m", "uv", "--version"])) return [...python, "-m", "uv"];
  console.error("Falha ao instalar o uv. Instale manualmente com: python -m pip install uv");
  process.exit(1);
}

function runChecked(cmd: string[], cwd = root, env: Record<string, string> = {}) {
  const proc = Bun.spawnSync({
    cmd,
    cwd,
    env: { ...process.env, ...env },
    stdout: "inherit",
    stderr: "inherit"
  });
  if (proc.exitCode !== 0) {
    process.exit(proc.exitCode ?? 1);
  }
}

async function checkOllama(host: string): Promise<void> {
  try {
    const response = await fetch(`${host}/api/tags`, {
      signal: AbortSignal.timeout(2000)
    });
    if (!response.ok) {
      console.warn(`Aviso: Ollama respondeu com HTTP ${response.status} em ${host}.`);
      console.warn("Verifique se o serviço local está ativo com: ollama serve");
      return;
    }
    const data = (await response.json()) as { models?: Array<{ name?: string }> };
    const count = Array.isArray(data.models) ? data.models.length : 0;
    console.log(`Ollama conectado em ${host} (${count} modelo(s) disponível(is)).`);
  } catch {
    console.warn(`Aviso: Ollama não está acessível em ${host}.`);
    console.warn(
      "A interface abrirá normalmente. Para gerar aventuras, inicie o Ollama com 'ollama serve' ou ajuste o endereço pelo botão Configurar."
    );
  }
}

async function openBrowser(url: string) {
  if (skipBrowser) return;
  await new Promise((resolveDelay) => setTimeout(resolveDelay, 1600));
  const candidates =
    process.platform === "darwin"
      ? [["open", url]]
      : isWindows
        ? [["cmd", "/c", "start", "", url]]
        : commandExists("powershell.exe")
          ? [["powershell.exe", "-NoProfile", "-Command", `Start-Process '${url}'`]]
          : [["xdg-open", url]];

  for (const cmd of candidates) {
    try {
      Bun.spawn({ cmd, stdout: "ignore", stderr: "ignore" });
      return;
    } catch {
      // tenta o próximo comando disponível
    }
  }
}

if (!commandExists("bun")) {
  console.error("Bun é obrigatório para iniciar o projeto.");
  process.exit(1);
}

const children: Array<ReturnType<typeof Bun.spawn>> = [];
let shuttingDown = false;

function shutdown() {
  if (shuttingDown) return;
  shuttingDown = true;
  for (const child of children) {
    try {
      child.kill();
    } catch {
      // processo já encerrado
    }
  }
}

process.on("SIGINT", () => {
  shutdown();
  process.exit(0);
});

process.on("SIGTERM", () => {
  shutdown();
  process.exit(0);
});

if (singleServerMode) {
  if (!existsSync(venvPython)) {
    const python = findPython();
    const uv = findUv(python);
    console.log("Ambiente virtual .venv ausente. Sincronizando dependências Python com uv...");
    runChecked([...uv, "sync", "--extra", "dev"], root, {
      UV_CACHE_DIR: uvCacheDir,
      UV_LINK_MODE: "copy"
    });
  }

  if (!existsSync(distIndex)) {
    if (!existsSync(join(frontend, "node_modules"))) {
      console.log("Instalando dependências do frontend com bun...");
      runChecked(["bun", "install"], frontend);
    }
    console.log("Build de frontend/dist ausente. Executando build da interface Web...");
    runChecked(["bun", "run", "--cwd", "frontend", "build"], root);
  }

  await checkOllama(ollamaHost);

  console.log(`Modo Servidor Único ativo em: ${apiUrl}`);
  console.log(`API REST/SSE disponível em:   ${apiUrl}/api`);

  const api = Bun.spawn({
    cmd: [venvPython, "-m", "dndllm26.main"],
    cwd: root,
    env: {
      ...process.env,
      PYTHONPATH: join(root, "backend"),
      API_RELOAD: "false"
    },
    stdout: "inherit",
    stderr: "inherit"
  });
  children.push(api);

  void openBrowser(apiUrl);

  const exitCode = await api.exited;
  shutdown();
  process.exit(exitCode ?? 0);
} else {
  const python = findPython();
  const uv = findUv(python);

  console.log("Sincronizando ambiente Python com uv...");
  runChecked([...uv, "sync", "--extra", "dev"], root, {
    UV_CACHE_DIR: uvCacheDir,
    UV_LINK_MODE: "copy"
  });

  console.log("Instalando dependências do frontend com bun...");
  runChecked(["bun", "install"], frontend);

  await checkOllama(ollamaHost);

  console.log(`API (FastAPI):    ${apiUrl}`);
  console.log(`Web (Vite proxy): ${webUrl}`);

  const api = Bun.spawn({
    cmd: [venvPython, "-m", "dndllm26.main"],
    cwd: root,
    env: {
      ...process.env,
      PYTHONPATH: join(root, "backend"),
      API_RELOAD: "true"
    },
    stdout: "inherit",
    stderr: "inherit"
  });

  const web = Bun.spawn({
    cmd: ["bun", "run", "dev", "--host", "127.0.0.1"],
    cwd: frontend,
    env: { ...process.env },
    stdout: "inherit",
    stderr: "inherit"
  });

  children.push(api, web);

  void openBrowser(webUrl);

  await Promise.race([api.exited, web.exited]);
  shutdown();
}
